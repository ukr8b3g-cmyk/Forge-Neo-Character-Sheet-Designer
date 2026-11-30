"""CPU regression checks. Uses the installed Gradio; Forge sampling is replaced with Pillow."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch

import gradio as gr
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from forge_turnaround import DEFAULTS, FACES, load_sheet, new_sheet, save_face, save_sheet

models = {name: NS(name=name, ids=[name, name.split("/")[-1].split(".")[0]],
                   hash=value, shorthash=value, sha256=value)
          for name, value in (("current", "123"), ("MOSS/front.safetensors", "456"))}
host = NS(script_callbacks=Mock(), sd_models=NS(model_data=NS(forge_loading_parameters={
    "checkpoint_info": models["current"]}), checkpoints_list=models, checkpoint_tiles=lambda: list(models)),
    sd_samplers=NS(all_samplers=[NS(name="Euler")]), sd_schedulers=NS(schedulers=[NS(label="Simple")]),
    infotext_utils=NS(image_from_url_text=lambda item: item[0], parse_generation_parameters=lambda *_: {}))
with patch.dict(sys.modules, modules=host):
    from scripts import forge_turnaround_tab as tab


def edits():
    return dict(common="silver hair <lora:original:0.6>", negative="blur", width=880, height=1184,
                steps=8, cfg=3, shift=5, sampler="Euler", scheduler="Simple", **DEFAULTS,
                side_extra="", back_extra="white bow", reuse_seed=True, manual_render=False, folder_name="",
                white_background=False, save_grid=True, **{key+"_extra": "" for key in FACES})


class SheetTest(unittest.TestCase):
    def setUp(self):
        self.front = Image.new("RGB", (90, 60), "red")
        self.state = new_sheet(self.front, {"prompt": "front", "info": "original"}, "current")

    def test_transfer(self):
        data = {"index_of_first_image": 1, "all_prompts": ["a", "b <lora:char:0.5>"],
                "all_negative_prompts": ["x", "y"], "all_seeds": [41, 42], "infotexts": ["grid","a","b"],
                "sd_model_name": "another"}
        with patch.dict(sys.modules, modules=host):
            def send(i):
                return tab.import_front([(self.front, None)], json.dumps(data), "", "", 8, "Euler", "Simple", 3, 5, 880, 1184, i)
            vals = send(2)
            self.assertEqual(vals[0]["records"]["front"]["seed"], 42)
            self.assertEqual(vals[6], "b <lora:char:0.5>")
            self.assertIsNone(vals[-2]["value"])
            data["sd_model_name"] = "front"
            self.assertEqual(send(2)[-2]["value"], "MOSS/front.safetensors")
            data["sd_model_hash"] = "123"
            self.assertEqual(send(2)[-2]["value"], "current")
            with self.assertRaises(gr.Error):
                send(0)

    def test_workflow(self):
        calls = []
        def sample(prompt, settings, seed, model, run):
            calls.append((prompt, seed))
            if len(calls) == 2:
                raise ValueError("interrupted")
            return Image.new("RGB", (24, 32), "blue"), {"info": prompt, "seed": 42}
        args = [edits()[key] for key in tab.FIELDS]
        with patch.object(tab, "selected_model", return_value="current"), patch.object(tab, "queued_image", sample):
            def act(key):
                return list(tab.generate(key, self.state, "current", *args))[-1]
            self.assertIn("interrupted", act("fill")[-1])
            self.assertEqual(set(self.state["images"]), {"front", "side"})
            self.assertNotIn("white bow", calls[0][0])
            act("fill")
            self.assertIn("white bow", calls[2][0])
            back = self.state["images"]["back"]
            act("back")
            self.assertEqual(calls[-1][1], 42)
            tab.decide(self.state, False)
            self.assertIs(back, self.state["images"]["back"])
            act("back")
            tab.decide(self.state, True)
            self.assertIsNot(back, self.state["images"]["back"])
        with tempfile.TemporaryDirectory() as root:
            folder = save_sheet(root, self.state, edits(), ["folder", "json"])
            reopened, saved = load_sheet(list(folder.iterdir()))
            self.assertEqual(saved, edits())
            self.assertEqual(reopened["images"]["front"].tobytes(), self.front.tobytes())
            with Image.open(folder / "sheet.png") as sheet:
                self.assertEqual(sheet.size, (2640, 1184))
                self.assertEqual(sheet.getpixel((0, 0)), (255, 255, 255))
                self.assertEqual(sheet.getpixel((440, 592)), (255, 0, 0))
            with self.assertRaises(ValueError):
                load_sheet([p for p in folder.iterdir() if p.name != "back.png"])

    def test_partial(self):
        with tempfile.TemporaryDirectory() as root:
            folder = save_sheet(root, self.state, edits(), ["folder", "json"])
            self.assertEqual({p.name for p in folder.iterdir()}, {"front.png", "sheet.json"})
            self.assertEqual(set(load_sheet(list(folder.iterdir()))[0]["images"]), {"front"})

    def test_face_workflow(self):
        settings = edits()
        for key in FACES:
            settings[key + "_extra"] = "detail-" + key
        args = [settings[key] for key in tab.FIELDS]
        with tempfile.TemporaryDirectory() as root, patch.object(tab, "output_folder", return_value=Path(root)), patch.object(
                tab, "queued_image", return_value=(self.front, {"info": "face metadata", "seed": 12})) as sample:
            for key in FACES:
                list(tab.run_view(key, self.state, "current", False, [], *args))
                prompt = sample.call_args.args[0]
                self.assertIn(settings["common"], prompt)
                self.assertIn(FACES[key][1], prompt)
                self.assertIn(settings[key + "_extra"], prompt)
                self.assertNotIn("white bow", prompt)
                self.assertNotIn("full-body", prompt)
                with Image.open(save_face(root, self.state, key)) as png:
                    self.assertEqual(png.info["parameters"], "face metadata")
            self.assertEqual(set(self.state["images"]), {"front", *FACES})
            first = next(iter(FACES))
            other = Image.new("RGB", (16, 12), "blue")
            sample.return_value = other, {"info": "candidate", "seed": 33}
            list(tab.run_view(first, self.state, "current", True, [], *args))
            self.assertIsNot(self.state["images"][first], other)
            tab.accept_candidate(self.state, True, "current", ["folder", "json"], *args)
            folder, = (f for f in Path(root).iterdir() if f.is_dir())
            loaded, saved = load_sheet(list(folder.iterdir()))
            self.assertEqual(loaded["images"][first].tobytes(), other.tobytes())
            self.assertEqual(saved[first + "_extra"], settings[first + "_extra"])
            list(tab.run_view("fill", self.state, "current", False, [], *args))
            folder = save_sheet(root, self.state, settings, ["folder"])
            with Image.open(folder / "sheet.png") as sheet:
                self.assertEqual(sheet.width, settings["width"] * 3)

    def test_draw_request(self):
        opts = NS(outdir_samples="",outdir_grids="",outdir_txt2img_samples="x",outdir_txt2img_grids="y")
        flags = NS(interrupted=False, skipped=False, stopping_generation=False)
        captured = {}
        result = NS(index_of_first_image=0, all_seeds=[42], infotexts=["real parameters"],
                    sd_model_name="current", images=[self.front])
        # closing() calls close on Forge's processing instance
        def make(**kw):
            captured.update(kw)
            return NS(**kw, close=lambda: None)
        fake = NS(**vars(host), processing=NS(StableDiffusionProcessingTxt2Img=make,process_images=lambda p:result),
                  shared=NS(opts=opts,state=flags),extra_networks=NS(parse_prompt=lambda p: (p, {})))
        with patch.dict(sys.modules,modules=fake):
            _, rec = tab.synthesize("side", edits(), -1, "current")
            self.assertEqual(captured["override_settings"], {})
            tab.synthesize("side", edits(), -1, "MOSS/front.safetensors")
            self.assertEqual(captured["override_settings"], {"sd_model_checkpoint": "MOSS/front.safetensors"})
            self.assertTrue(captured["override_settings_restore_afterwards"])
        self.assertEqual((captured["width"],captured["height"],captured["n_iter"],captured["batch_size"]),(880,1184,1,1))
        self.assertNotIn("init_images", captured)
        self.assertEqual(rec["seed"],42)

    def test_autosave_and_reopen(self):
        args = [edits()[key] for key in tab.FIELDS]
        chosen = "MOSS/front.safetensors"
        with tempfile.TemporaryDirectory() as tmp, patch.dict(sys.modules, modules=host), patch.object(
                tab, "output_folder", return_value=Path(tmp)), patch.object(
                tab, "queued_image", return_value=(self.front, {"info": "sample", "seed": 42})):
            def run(action, auto):
                return list(tab.run_view(action, self.state, chosen, auto, ["folder", "json"], *args))[-1]
            run("side", False)
            self.assertEqual(list(Path(tmp).iterdir()), [])
            run("fill", True)
            folders = list(Path(tmp).iterdir())
            self.assertEqual(len(folders), 1)
            self.assertEqual(tab.open_saved(list(folders[0].iterdir()))[-2]["value"], chosen)
            run("back", True)
            tab.decide(self.state, False)
            self.assertEqual(list(Path(tmp).iterdir()), folders)
            run("side", True)
            tab.accept_candidate(self.state, True, chosen, ["folder", "json"], *args)
            self.assertEqual(len(list(Path(tmp).iterdir())), 2)

    def test_save_options_independent(self):
        for options in ([], ["folder"], ["json"], ["folder", "json"]):
            with self.subTest(options=options), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                path = save_sheet(root, self.state, edits(), options)
                grouped = "folder" in options
                self.assertEqual(path.is_dir(), grouped)
                self.assertEqual(any(f.is_dir() for f in root.iterdir()), grouped)
                files = list((path if grouped else root).iterdir())
                self.assertEqual(any(p.suffix == ".json" for p in files), "json" in options)
                if "json" in options:
                    loaded, _ = load_sheet(files)
                    self.assertEqual(loaded["images"]["front"].tobytes(), self.front.tobytes())
                with self.assertRaises(FileNotFoundError):
                    save_sheet(root/"unknown", self.state, edits())
                self.assertFalse((root/"unknown").exists())

    def test_gradio_merge(self):
        with patch.dict(sys.modules,modules=host):
            with gr.Blocks() as inputs:
                for key in tab.SOURCE_IDS:
                    tab.remember(gr.Gallery(elem_id=key) if key.endswith("gallery") else gr.Textbox(elem_id=key))
            extension, _, _ = tab.build_tab()[0]
            with gr.Blocks() as app:
                inputs.render()
                extension.render()
            cfg = app.get_config_file()
            ids = {item["props"].get("elem_id"): item["id"] for item in cfg["components"]}
            dep = next(d for d in cfg["dependencies"] if d.get("js") and "forgeTurnaroundSelection" in d["js"])
            self.assertEqual(dep["inputs"][:-1], [ids[key] for key in tab.SOURCE_IDS[:2]])
            self.assertTrue(any(d["types"]["generator"] for d in cfg["dependencies"]))
            self.assertIn("forge_turnaround_import", ids)

    def test_render_modes_and_background(self):
        job = dict(steps=11, width=640, height=768, sampler_name="source sampler", cfg_scale=4)
        with patch.dict(sys.modules, modules=host):
            loaded = tab.import_front([(self.front, None)], json.dumps(job), "", "", 20, "other",
                                      "Simple", 7, 5, 880, 1184, 0)
        state = loaded[0]
        base = state["records"]["front"]["render"]
        self.assertEqual([base[k] for k in ("steps","width","height","sampler","cfg")], [11,640,768,"source sampler",4])
        settings = edits()
        for manual in (False, True):
            for white in (False, True):
                settings.update(manual_render=manual, white_background=white)
                args = [settings[key] for key in tab.FIELDS]
                with patch.object(tab, "queued_image", return_value=(self.front, {"seed": 4})) as sample:
                    list(tab.generate("side", state, "current", *args))
                    self.assertEqual(sample.call_args.args[1]["steps"], 8 if manual else 11)
                    self.assertEqual("solid white background" in sample.call_args.args[0], white)
                    if state["candidate"]:
                        tab.decide(state, False)

    def test_named_folder_and_grid(self):
        self.state["images"].update(side=self.front, back=self.front)
        self.state["records"].update(side={}, back={})
        with tempfile.TemporaryDirectory() as tmp:
            settings = dict(edits(), folder_name="テスト", save_grid=False)
            first = save_sheet(tmp, self.state, settings, ["folder", "json"])
            self.assertEqual(first.name, "テスト")
            self.assertFalse((first / "sheet.png").exists())
            self.assertEqual(load_sheet(list(first.iterdir()))[1], settings)
            second = save_sheet(tmp, self.state, dict(settings, save_grid=True), ["folder"])
            self.assertEqual(second.name, "テスト-2")
            self.assertTrue((second / "sheet.png").exists())
            with self.assertRaises(ValueError):
                save_sheet(tmp, self.state, dict(settings, folder_name="../escape"), ["folder"])


if __name__ == "__main__":
    unittest.main()
