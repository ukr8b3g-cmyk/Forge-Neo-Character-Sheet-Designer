"""Exercise Qwen compilation and Gradio callback wiring without loading model weights."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import sys

import gradio as gr
import piexif
import piexif.helper
from PIL import Image, ImageDraw
from forge_qwen_editor import EDITOR_PRESETS, NAMES, assemble, build_editor, make_plan, ordered_images, process_qwen
from forge_qwen_sheet_core.adaptive_layout import ART_SIZES, FAMILIES, PORTRAIT_LANDMARKS
from forge_qwen_sheet_core.multi_guide_geometry import panel_bounds
from forge_qwen_sheet_core.multi_reference_compiler import MULTI_PRESETS


class QwenSheetTest(unittest.TestCase):
    def setUp(self):
        self.front = Image.new("RGB", (32, 48), "navy")
        self.hands = Image.new("RGB", (32, 32), "gold")

    def settings(self, views, layout=True):
        return [views, "reference", "worn", "reference", "reference", layout, "none",
                True, 880, 1184, 1120, {}, {}, self.front,
                None, "same_character", self.hands, "hands", None, "face"]

    def test_plan_and_inputs(self):
        settings = self.settings(list(NAMES))
        _, items, sources = make_plan(*settings, separate=True)
        self.assertEqual([i["view_id"] for i in items], list(NAMES))
        self.assertEqual((items[0]["width"], items[0]["height"]), (880, 1184))
        face_refs = ordered_images(items[0], sources, "worn")
        self.assertEqual(face_refs[0].size, (880, 1184))
        self.assertIs(face_refs[1], self.front)
        self.assertNotIn(self.hands, face_refs)
        hand_item = next(i for i in items if i["view_id"] == "hands")
        self.assertIs(ordered_images(hand_item, sources, "worn")[-1], self.hands)
        settings[1] = "none"
        self.assertEqual(len(make_plan(*settings,separate=True)[1]), 11)
        settings[0],settings[1] = ["body_3q_right"], "reference"
        angle = make_plan(*settings, separate=True)[1][0]
        self.assertIn("45 degrees toward the right", angle["prompt"])
        self.assertNotIn("full-body front", angle["prompt"])
        self.assertEqual(angle["reference_plan"][0]["source"], "character_image")

    def test_native_hook_uses_selected_images_and_clears_cache(self):
        model = SimpleNamespace(ref_latents=[])
        req = SimpleNamespace(sd_model=model)
        class Stitch:
            cached_parameters = "previous"
            def title(self):
                return "ImageStitch Integrated"
            def process(self, p, enabled, gallery):
                self.images = [image for image, _ in gallery]
                p.sd_model.ref_latents.extend(self.images)
            def reset_references(self, p):
                p.sd_model.ref_latents.clear()
        stitch = Stitch()
        scripts = SimpleNamespace(ScriptRunner=object, scripts_txt2img=SimpleNamespace(alwayson_scripts=[stitch]))
        modules = SimpleNamespace(scripts=scripts, shared=SimpleNamespace(sd_model=model, opts=SimpleNamespace(qwen21_do_reference=True)))
        args = SimpleNamespace(dynamic_args=SimpleNamespace(qwen21=True, klein=False, ref_latents=[]))
        with patch.dict(sys.modules, {"modules": modules, "backend.args": args}):
            def sample(p):
                p.scripts.process(p)
                self.assertEqual(model.ref_latents, [self.front, self.hands])
                raise ValueError("sampling interrupted")
            for arch in ("qwen21", "klein"):
                with self.subTest(arch=arch):
                    args.dynamic_args.qwen21 = arch == "qwen21"
                    args.dynamic_args.klein = arch == "klein"
                    if args.dynamic_args.klein:
                        modules.shared.opts.klein_do_reference = True
                        args.dynamic_args.ref_latents = [self.front]
                    Stitch.cached_parameters = "previous"
                    with self.assertRaisesRegex(ValueError, "sampling interrupted"):
                        process_qwen(req, [self.front, self.hands], sample)
                    self.assertEqual(model.ref_latents, [])
                    self.assertEqual(args.dynamic_args.ref_latents, [])
                    self.assertIsNone(Stitch.cached_parameters)
            modules.shared.opts.klein_do_reference = False
            with self.assertRaisesRegex(ValueError, r"\[Klein\] Enable Reference"):
                process_qwen(req, [self.front], sample)

    def test_auto_sheet_uses_shared_scale_and_borderless_guides(self):
        for preset in ("five", "turnaround", "head", "detail"):
            with self.subTest(preset=preset):
                settings = self.settings(list(MULTI_PRESETS[preset]))
                settings[7] = False
                _, (item,), sources = make_plan(*settings)
                layout = item["layout"]
                self.assertEqual(layout["canvas"], [item["width"], item["height"]])
                self.assertEqual(item["pixel_count"], item["width"] * item["height"])
                self.assertTrue(layout["borderless"])
                guide = ordered_images(item, sources, "worn")[0]
                self.assertEqual(guide.size, tuple(layout["canvas"]))
                for panel in layout["panels"]:
                    x, y, right, bottom = panel_bounds(layout, panel)
                    self.assertEqual(guide.getpixel((x, y)), (255, 255, 255))
                    if panel["id"] in FAMILIES[1]:
                        self.assertEqual((right - x, bottom - y), (640, 1120))
                poses = [layout["artwork"][view]["rect"] for view in FAMILIES[1] if view in layout["artwork"]]
                self.assertLessEqual(len({(y + height, height) for _, y, _, height in poses}), 1)
                heads = [rect[3] * PORTRAIT_LANDMARKS[view][1] / ART_SIZES[view][1]
                         for view in PORTRAIT_LANDMARKS if view in layout["artwork"]
                         for rect in [layout["artwork"][view]["rect"]]]
                self.assertLessEqual(max(heads, default=0) - min(heads, default=0), 1)
                self.assertIn("Omit panel borders", item["prompt"])
                settings[5] = False
                self.assertEqual(make_plan(*settings)[1][0]["layout"], layout)

    def test_assembly_aligns_separate_body_drawings(self):
        settings = self.settings(list(FAMILIES[1]), False)
        settings[7] = False
        results = {}
        for view, rect in zip(FAMILIES[1], ((40, 33, 208, 390), (140, 85, 212, 350), (50, 25, 249, 446))):
            tile = Image.new("RGB", (300, 480), "white")
            ImageDraw.Draw(tile).rectangle(rect, fill="navy")
            results[view] = (tile, {})
        for clothing in ("reference", "none"):
            with self.subTest(clothing=clothing):
                settings[1] = clothing
                _, (item,), _ = make_plan(*settings)
                layout = item["layout"]
                output = assemble(layout, results)
                self.assertEqual(output.size, tuple(layout["canvas"]))
                heights, soles = [], []
                for panel in layout["panels"]:
                    x, y, right, bottom = panel_bounds(layout, panel)
                    tile = output.crop((x, y, right, bottom)).convert("L")
                    bounds = tile.point(lambda pixel: 255 if pixel < 128 else 0).getbbox()
                    self.assertGreater(bounds[0], 0)
                    self.assertLess(bounds[2], right - x)
                    heights.append(bounds[3] - bounds[1])
                    soles.append(y + bounds[3])
                self.assertLessEqual(max(heights) - min(heights), 10)
                self.assertLessEqual(max(soles) - min(soles), 8)

    def test_generation_retry_reassemble_and_save(self):
        with tempfile.TemporaryDirectory() as out:
            calls = []
            def sample(prompt, config, seed, model, run):
                calls.append((config["references"], seed))
                return Image.new("RGB", (24, 36), (len(calls), 0, 0)), {"info": prompt, "seed": 17}
            with gr.Blocks() as block:
                build_editor({}, sample, lambda: "active", lambda: Path(out), lambda state: None)
            handlers = [fn.fn for fn in block.fns.values() if fn.fn]
            batch, single = [fn for fn in handlers if fn.__name__ == "run"]
            accept = next(fn for fn in handlers if fn.__name__ == "choose")
            rebuild = next(fn for fn in handlers if fn.__name__ == "rebuild_sheet")
            state = {"images": {}, "pending": None}
            views = ["face_front", "body_front", "body_left", "body_back"]
            settings = self.settings(views, False)
            args = [state, "body_back", True, True, False, "", *settings, 8, "Euler", "Simple", 1, 3, "", -1]
            list(batch(*args))
            self.assertEqual(set(state["images"]), {*views, "assembled"})
            original = state["images"]["body_back"]
            list(single(*args))
            self.assertIs(state["images"]["body_back"], original)
            self.assertEqual(calls[-1][1], 17)
            accept(state, True, True)
            self.assertNotIn("assembled", state["images"])
            self.assertIsNot(state["images"]["body_back"], original)
            rebuild(state, True, *settings)
            self.assertEqual(state["images"]["assembled"][0].size, (880,1184))
            saved = list(Path(out).glob("*.webp"))
            self.assertEqual(len(saved), 2)
            with Image.open(next(p for p in saved if "body_back" in p.name)) as rear:
                self.assertEqual(rear.format, "WEBP")
                comment = piexif.load(rear.info["exif"])["Exif"][piexif.ExifIFD.UserComment]
                self.assertIn("rear", piexif.helper.UserComment.load(comment))

    def test_empty_active_size_fields_are_reported_before_rendering(self):
        def sample(*args):
            self.fail("Generation started with an empty required size")

        with gr.Blocks() as block:
            build_editor({}, sample, lambda: "active", lambda: Path("."), lambda _: None)
        handlers = [fn.fn for fn in block.fns.values() if fn.fn]
        generate, regenerate = [fn for fn in handlers if fn.__name__ == "run"]
        preview = next(fn for fn in handlers if fn.__name__ == "preview_plan")
        rebuild = next(fn for fn in handlers if fn.__name__ == "rebuild_sheet")
        refresh = next(fn for fn in handlers if fn.__name__ == "refresh_results")
        views = ["body_front"]
        previous = {views[0]: (self.front, {"seed": 1})}
        state = {"images": previous, "pending": None}
        sampling = (8, "Euler", "Simple", 1, 3, "", -1)

        for size_fields, expected in (
            ((True, None, 1184, 1120), "Enter Width"),
            ((True, 880, None, 1120), "Enter Height"),
            ((True, None, None, 1120), "Enter Width and Height"),
            ((False, 880, 1184, None), "Enter Auto panel height"),
        ):
            settings = self.settings(views, False)
            settings[7:11] = size_fields
            with self.subTest(size_fields=size_fields):
                with self.assertRaisesRegex(gr.Error, expected):
                    list(generate(state, views[0], False, False, False, "", *settings, *sampling))
                with self.assertRaisesRegex(gr.Error, expected):
                    list(regenerate(state, "body_3q_right", False, False, False, "", *settings, *sampling))
                with self.assertRaisesRegex(gr.Error, expected):
                    preview(state, False, "", *settings)
                with self.assertRaisesRegex(gr.Error, expected):
                    rebuild(state, False, *settings)
                ids, cards, _, _ = refresh(views, "reference", state, views[0], False, *size_fields)
                self.assertEqual(ids, views)
                self.assertIs(cards["value"][0][0], self.front)
                self.assertEqual(state, {"images": previous, "pending": None})

        settings[7:11] = (True, 880, 1184, None)
        item, = make_plan(*settings)[1]
        self.assertEqual((item["width"], item["height"]), (880, 1184))
        settings[7:11] = (False, None, None, 1120)
        item, = make_plan(*settings)[1]
        self.assertGreater(item["width"], 0)
        self.assertGreater(item["height"], 0)

    def test_individual_batch_checks_sheet_size_before_generating(self):
        calls = []

        def sample(prompt, config, seed, model, run):
            calls.append(prompt)
            return self.front, {"seed": 17}

        with gr.Blocks() as block:
            build_editor({}, sample, lambda: "active", lambda: Path("."), lambda _: None)
        generate = next(fn.fn for fn in block.fns.values() if fn.fn and fn.fn.__name__ == "run")
        views = list(EDITOR_PRESETS["detail"])
        settings = self.settings(views, False)
        settings[7] = False
        previous = {views[0]: (self.front, {"seed": 1})}
        state = {"images": previous, "pending": None}

        def run(height, combine):
            calls.clear()
            settings[10] = height
            return list(generate(state, views[0], True, combine, False, "", *settings,
                                 8, "Euler", "Simple", 1, 3, "", -1))

        for height in (6560, 8192):
            with self.subTest(height=height):
                rejected, = run(height, True)
                self.assertIn("合成", rejected[3])
                self.assertFalse(rejected[4]["active"])
                self.assertFalse(calls)
                self.assertIs(state["images"], previous)
                self.assertNotIn("run", state)

        completed = run(8192, False)[-1]
        self.assertIn("完了 9/9", completed[3])
        self.assertFalse(completed[4]["active"])
        self.assertEqual(len(calls), len(views))
        self.assertEqual(set(state["images"]), set(views))

        combined = run(1120, True)[-1]
        self.assertIn("完了 9/9", combined[3])
        self.assertFalse(combined[4]["active"])
        self.assertEqual(len(calls), len(views))
        self.assertEqual(set(state["images"]), {*views, "assembled"})
        self.assertEqual(set(state["assembled_boxes"]), set(views))

    def test_sheet_images_stay_with_their_original_view_selection(self):
        with gr.Blocks() as block:
            build_editor({}, None, lambda: "active", lambda: Path("."), lambda _: None)
        callbacks = {fn.fn.__name__: fn.fn for fn in block.fns.values() if fn.fn}
        refresh = callbacks["refresh_results"]
        five = list(EDITOR_PRESETS["five"])
        nine, _, _, separate, combine = callbacks["select_preset"]("detail")
        self.assertEqual(nine, list(FAMILIES[0] + FAMILIES[1]))
        self.assertTrue(separate and combine)
        for preset, individual in (("head", True), ("five", False), ("turnaround", False)):
            views, _, _, separate, combine = callbacks["select_preset"](preset)
            self.assertEqual(views, list(EDITOR_PRESETS[preset]))
            self.assertEqual((separate, combine), (individual, individual))
        params = ["body_front", False, False, 880, 1184, 1120]
        source = (self.front, {})
        state = {"images": dict.fromkeys(five, source), "sheet": source,
                 "sheet_boxes": {v: (i * 4, 0, i * 4 + 4, 48) for i,v in enumerate(five)}}
        ids, cards, sheet, _ = refresh(five, "reference", state, *params)
        self.assertEqual(ids, five)
        self.assertEqual(len(cards["value"]), 5)
        self.assertIs(sheet["value"], self.front)
        ids, cards, sheet, _ = refresh(nine, "reference", state, *params)
        self.assertEqual(ids, [])
        self.assertEqual(cards["value"], [])
        self.assertFalse(sheet["visible"])
        state["images"]["body_front"] = (self.hands, {})
        state["replaced"] = {"body_front"}
        ids, cards, sheet, _ = refresh(nine, "reference", state, *params)
        self.assertEqual(ids, ["body_front"])
        self.assertEqual(cards["value"], [(self.hands, NAMES["body_front"])])
        self.assertFalse(sheet["visible"])
        self.assertTrue(refresh(five, "reference", state, *params)[2]["visible"])

        state = {"images": dict.fromkeys(list(NAMES), source), "sheet": source,
                 "sheet_boxes": dict.fromkeys(list(NAMES), (0, 0, 32, 48))}
        self.assertEqual(refresh(five, "reference", state, *params)[0], [])
        self.assertEqual(refresh(nine, "reference", state, *params)[0], [])
        ids, cards, sheet, _ = refresh(nine, "reference", {"images": {nine[-1]: source}}, *params)
        self.assertEqual(ids, [nine[-1]])
        self.assertEqual(len(cards["value"]), 1)
        self.assertFalse(sheet["visible"])
