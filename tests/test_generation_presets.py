"""Exercise the preset buttons against a Forge model list without loading weights."""
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import gradio as gr

from forge_qwen_editor import (
    FORGE_PROFILE, KLEIN_DEFAULTS, KLEIN_PRESET, PROFILE_HOST, PROFILE_OPTION,
    PROFILE_PARAMS, bind_profiles_if_ready, delete_profile, profile_choices,
)


class GenerationPresetTest(unittest.TestCase):
    def setUp(self):
        self.opts = SimpleNamespace(
            data_labels={f"{arch}_t2i_{key}" for arch in ("klein", "qwen21") for key in PROFILE_PARAMS.values()},
            forge_unet_storage_dtype_klein="Automatic", forge_unet_storage_dtype_qwen21="Automatic",
            sd_checkpoint_dropdown_use_short=False, sd_modules_dropdown_use_short=True,
            qwen21_t2i_step=24, klein_t2i_width=768, save=Mock(),
        )
        self.opts.set = lambda key, value: setattr(self.opts, key, value)
        shared = SimpleNamespace(opts=self.opts, config_filename="unused")
        alias = KLEIN_DEFAULTS["checkpoint"]
        self.klein = SimpleNamespace(name=f"subfolder/{alias}.safetensors", short_title=alias)
        self.custom = SimpleNamespace(name="my-model.safetensors", short_title="my-model")
        aliases = {alias: self.klein, self.klein.name: self.klein, self.custom.name: self.custom}
        self.host = Mock()
        self.host.module_list = {v: "shared/" + v for v in [*KLEIN_DEFAULTS["modules"], "alternate-encoder"]}
        self.enterContext(patch.dict(sys.modules, {
            "modules": SimpleNamespace(shared=shared, sd_models=SimpleNamespace(checkpoint_aliases=aliases)),
            "modules_forge": SimpleNamespace(main_entry=self.host),
        }))
        with gr.Blocks() as block:
            sources = {k: gr.Textbox() for k in PROFILE_HOST[1:]}
            sources[PROFILE_HOST[0]] = gr.Dropdown(["qwen21", "klein"])
            sources["_profile_controls"] = (
                gr.Dropdown(profile_choices()), gr.Button(), gr.Textbox(), gr.Button(),
                gr.Button(), gr.Textbox(), gr.Number(), gr.Number(),
            )
            bind_profiles_if_ready(sources)
        self.callbacks = {fn.fn.__name__: fn.fn for fn in block.fns.values() if fn.fn}

    def load(self, name=KLEIN_PRESET, arch="qwen21"):
        updates, remembered = self.callbacks["load_profile"](name, "en", arch, 4, 2.5)
        self.assertEqual(len(updates), len(PROFILE_HOST) + 2)
        return dict(zip(PROFILE_HOST, updates)), updates[-2:], remembered

    def test_load_switches_architecture_and_reapplies_on_same_model(self):
        for arch in ("qwen21", "klein"):
            with self.subTest(arch=arch):
                fields, pair, remembered = self.load(arch=arch)
                self.assertEqual(fields["forge_ui_preset"], "klein" if arch == "qwen21" else gr.skip())
                self.assertEqual(fields["setting_sd_model_checkpoint"], self.klein.name)
                self.assertEqual(fields["setting_sd_modules"], KLEIN_DEFAULTS["modules"])
                self.assertEqual(pair, [8, 1.0])
                self.assertEqual(remembered, [self.klein.name, 8, 1.0])
                self.assertEqual((fields["txt2img_steps"], fields["txt2img_cfg_scale"]), (8, 1.0))
                self.assertEqual((fields["txt2img_sampling"], fields["txt2img_scheduler"]), ("Euler", "Beta"))
                self.assertEqual(fields["txt2img_seed"], gr.skip())
                self.assertEqual(fields["txt2img_width"], gr.skip())
                self.assertEqual(self.opts.klein_t2i_width, 768)
                self.assertEqual(self.opts.qwen21_t2i_step, 24)
        self.opts.forge_checkpoint_qwen21 = self.custom.name
        self.opts.qwen21_t2i_cfg = 2.5
        fields, pair, remembered = self.load(FORGE_PROFILE, arch="klein")
        self.assertEqual((fields["forge_ui_preset"], pair, remembered), ("qwen21", [24, 2.5], None))

    def test_change_files_save_and_restore_factory_preset(self):
        render = (14, "Euler", "Simple", 2.0, 3, 768, 960, 42)
        self.callbacks["save_current"](KLEIN_PRESET, "", "en", 10, 1.5, "klein",
                                       self.custom.name, ["alternate-encoder"], *render)
        self.assertEqual(profile_choices().count(KLEIN_PRESET), 1)
        fields, pair, _ = self.load()
        self.assertEqual((fields["setting_sd_model_checkpoint"], fields["setting_sd_modules"]),
                         (self.custom.name, ["alternate-encoder"]))
        self.assertEqual((pair, fields["txt2img_seed"]), ([10, 1.5], 42))
        # Named Qwen presets written before v0.9.2 had no architecture field.
        profiles = getattr(self.opts, PROFILE_OPTION)
        profiles["old Qwen"] = {k: v for k, v in profiles[KLEIN_PRESET].items() if k != "arch"}
        self.assertEqual(self.load("old Qwen", "klein")[0]["forge_ui_preset"], "qwen21")
        self.assertEqual(delete_profile(KLEIN_PRESET, "en", False), (gr.skip(), gr.skip()))
        delete_profile(KLEIN_PRESET, "en", True)
        self.assertIn("old Qwen", profile_choices())
        self.assertEqual(self.load()[1], [8, 1.0])

    def test_missing_component_leaves_forge_settings_intact(self):
        missing = KLEIN_DEFAULTS["modules"][-1]
        del self.host.module_list[missing]
        with self.assertRaises(gr.Error) as error:
            self.load()
        self.assertIn(missing, str(error.exception))
        self.opts.save.assert_not_called()
        self.host.checkpoint_change.assert_not_called()
        self.assertFalse(hasattr(self.opts, "forge_checkpoint_klein"))
