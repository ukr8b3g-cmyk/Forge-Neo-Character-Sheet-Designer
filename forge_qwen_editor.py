"""Reference editing in the Forge Character Sheet tab."""
from html import escape
from pathlib import Path
from itertools import groupby
from time import monotonic
import json
from uuid import uuid4

import gradio as gr
import piexif
import piexif.helper
from gradio.context import Context
from PIL import Image, ImageChops, ImageOps

from forge_qwen_sheet_core.common.state import PART_IDS, StateValidationError
from forge_qwen_sheet_core.adaptive_layout import FAMILIES, auto_view_size, artwork_placements
from forge_qwen_sheet_core.compiler import STYLE_PROMPTS
from forge_qwen_sheet_core.multi_guide_geometry import panel_bounds
from forge_qwen_sheet_core.multi_layout_image import render_layout_image
from forge_qwen_sheet_core.multi_reference_compiler import MULTI_PRESETS, MULTI_VIEW_IDS
from forge_qwen_sheet_core.reference_plan import EXTRA_INPUTS, REFERENCE_ROLES
from forge_qwen_sheet_core.reference_v12_compiler import DEFAULT_V12_STATE_JSON, _view_instruction
from forge_qwen_sheet_core.reference_v13_compiler import compile_output_plan_v13, effective_state, parse_v13_state

NAMES = dict(zip(MULTI_VIEW_IDS, (
    "顔・正面", "顔・左横", "顔・右横", "顔・左斜め", "顔・右斜め", "顔・背面",
    "全身・正面", "全身・左横", "全身・背面", "衣装・正面", "衣装・背面", "手", "履物"), strict=True))
EDITOR_VIEWS = FAMILIES[0] + FAMILIES[1]
EDITOR_PRESETS = {**MULTI_PRESETS, "detail": EDITOR_VIEWS}
INDIVIDUAL_PRESETS = {"detail", "head"}
CHOICES = [(NAMES[key], key) for key in EDITOR_VIEWS]
TARGET_NAMES = ("Front portrait", "Left profile", "Right profile", "Left three-quarter portrait",
                "Right three-quarter portrait", "Rear portrait", "Front body", "Left side body",
                "Rear body")
BODY_ANGLES = {"body_3q_left": ("全身・左斜め", "left"), "body_3q_right": ("全身・右斜め", "right")}
def angle_instruction(key):
    direction = BODY_ANGLES[key][1]
    return (f"Show the entire figure from head to feet at eye level, halfway between front and side. "
            f"The face, chest, hips and feet turn 45 degrees toward the {direction} edge of the image. "
            f"The nose points to image-{direction}, both eyes visible, the far eye foreshortened. "
            "Show the near shoulder in front of the far shoulder. Preserve the original stance.")

RENDER_IDS = ("txt2img_steps", "txt2img_sampling", "txt2img_scheduler", "txt2img_cfg_scale",
              "txt2img_distilled_cfg_scale", "txt2img_neg_prompt", "txt2img_seed")


def apply_render_size(size, manual, width, height, panel_height):
    fields = (("幅", "Width", width), ("高さ", "Height", height)) if manual else (
        ("自動配置の基準高", "Auto panel height", panel_height),
    )
    missing = [(ja, en) for ja, en, value in fields if value is None]
    if missing:
        ja_labels = "、".join(f"「{ja}」" for ja, _ in missing)
        en_labels = " and ".join(en for _, en in missing)
        raise StateValidationError(f"{ja_labels}を入力してください。 / Enter {en_labels}.", "missing_size")
    if panel_height is not None:
        size["body_height"] = int(panel_height)
    if manual:
        size.update(mode="manual", manual_width=int(width), manual_height=int(height))


def make_plan(views, clothing, mode, hands, feet, layout, style, manual, width, height, panel_height,
              edits, parts, main, *extras, separate=False, strict=True):
    state = json.loads(DEFAULT_V12_STATE_JSON)
    angle = views[0] if len(views) == 1 and views[0] in BODY_ANGLES else None
    overrides = {k:v for k,v in edits.items() if k in NAMES}
    if angle:
        # The upstream atlas has no oblique full-body guide.
        views, layout = ["body_front"], False
        overrides["body_front"] = edits.get(angle, angle_instruction(angle))
    state.update(views=views, clothing_type=clothing, clothing_mode=mode, hand_state=hands,
                 footwear_state=feet, view_prompts=overrides, part_prompts=parts,
                 reference_roles=dict(zip(EXTRA_INPUTS, extras[1::2], strict=True)))
    apply_render_size(state["size"], manual, width, height, panel_height)
    saved = parse_v13_state(json.dumps(state))
    sources = dict(zip(("character_image", *EXTRA_INPUTS), (main, *extras[::2]), strict=True))
    plan = compile_output_plan_v13(effective_state(saved), strict=strict, use_layout_image=layout,
                                   style=style, batch_out=separate,
                                   reference_presence={k: v is not None for k, v in sources.items()})
    if angle:
        item, = plan["items"]
        label = _view_instruction(saved,"body_front")[0]
        item["prompt"] = item["prompt"].replace("single illustration: "+label+".",
                                                 "single illustration: full-body three-quarter view.", 1)
        item["view_id"] = angle
    return saved, plan["items"], sources


def ordered_images(item, sources, clothing_mode):
    return [render_layout_image(item["layout"], clothing_mode=clothing_mode)
            if entry["source"] == "layout_image" else sources[entry["source"]]
            for entry in item["reference_plan"]]


def process_qwen(p, references, process_images):
    from backend.args import dynamic_args
    from modules import scripts, shared
    stitch = next((s for s in scripts.scripts_txt2img.alwayson_scripts
                   if s.title() == "ImageStitch Integrated"), None)
    if stitch is None:
        raise ValueError("Forge ImageStitch Integrated is unavailable.")

    class ReferenceRunner(scripts.ScriptRunner):
        def process(self, request):
            if dynamic_args.qwen21:
                if not shared.opts.qwen21_do_reference:
                    raise ValueError("Turn on [Qwen 2.1] Enable Reference in Forge.")
            elif getattr(dynamic_args, "klein", False):
                if not shared.opts.klein_do_reference:
                    raise ValueError("Turn on [Klein] Enable Reference in Forge.")
            else:
                raise ValueError("Select a Qwen Image 2.1 or FLUX.2 Klein checkpoint in Forge.")
            stitch.process(request, True, [(image, None) for image in references])
            if len(request.sd_model.ref_latents) != len(references):
                raise ValueError("Forge did not encode all selected reference images.")

    p.scripts = ReferenceRunner()
    try:
        return process_images(p)
    finally:
        if (dynamic_args.qwen21 or getattr(dynamic_args, "klein", False)) and shared.sd_model is not None:
            stitch.reset_references(p)
            if getattr(dynamic_args, "klein", False):
                dynamic_args.ref_latents.clear()
            type(stitch).cached_parameters = None


def assemble(layout, results):
    canvas = Image.new("RGB", tuple(layout["canvas"]), "white")
    boxes = {panel["id"]: panel_bounds(layout, panel) for panel in layout["panels"]}
    aligned = aligned_sheet_art(boxes, results)
    for view, (left, top, right, bottom) in boxes.items():
        if view in aligned:
            tile, y = aligned[view]
        else:
            tile = ImageOps.contain(results[view][0].convert("RGBA"), (right - left, bottom - top),
                                    Image.Resampling.LANCZOS)
            y = (top + bottom - tile.height) // 2
        canvas.paste(tile, ((left + right - tile.width) // 2, y), tile)
    return canvas


def aligned_sheet_art(boxes, results):
    """Fit comparable white-background studies to one scale within each group."""
    aligned = {}
    for family in FAMILIES[:2]:
        views = [view for view in family if view in boxes]
        if len(views) < 2:
            continue
        artwork = {}
        for view in views:
            image = results[view][0]
            bounds, background = drawing_bounds(image)
            if bounds and min(background) >= 238:
                artwork[view] = image.crop(bounds).convert("RGBA")
        if len(artwork) != len(views):
            continue
        fits = []
        for view, art in artwork.items():
            left, top, right, bottom = boxes[view]
            width, height = right - left, bottom - top
            fits.append(min(round(height * .90), int(width * .90 * art.height / art.width)))
        height = max(1, min(fits))
        for view, art in artwork.items():
            _, top, _, bottom = boxes[view]
            width = max(1, round(height * art.width / art.height))
            tile = art.resize((width, height), Image.Resampling.LANCZOS)
            y = (top + bottom - tile.height) // 2
            aligned[view] = tile, y
    return aligned


def save_outputs(results, folder):
    if not results:
        raise gr.Error("No generated images to save.")
    prefix = uuid4().hex[:12]
    folder.mkdir(parents=True, exist_ok=True)
    for view, (image, record) in results.items():
        info = record.get("info")
        metadata = piexif.dump({"Exif": {piexif.ExifIFD.UserComment:
            piexif.helper.UserComment.dump(info, encoding="unicode")}}) if info else b""
        path = folder / f"qwen-sheet-{prefix}-{view}.webp"
        with path.open("xb") as file:
            image.save(file, "WEBP", lossless=True, exif=metadata)
    return str(folder.resolve())


def result_views(selected, clothing):
    return [key for key in NAMES if key in (selected or ()) and not (clothing == "none" and key.startswith("clothing_"))]


def visible_outputs(state, ids, *, sheet_ids):
    images = state["images"]
    sheet_boxes = state.get("sheet_boxes", {})
    if "assembled" in images and set(sheet_ids) == set(state.get("assembled_boxes", {})):
        return {**{key: images[key] for key in ids if key in images}, "assembled": images["assembled"]}
    if state.get("sheet") and set(sheet_boxes) == set(sheet_ids):
        return {key: item for key, item in sheet_outputs(state).items() if key == "sheet" or key in ids}
    # Crops inferred from a single sheet belong to that sheet's layout.
    replaced = state.get("replaced", ())
    return {key: images[key] for key in ids if key in images and (key not in sheet_boxes or key in replaced)}


def plain_background_mask(image):
    sample = image.convert("RGB")
    sample.thumbnail((384,384))
    w, h = sample.size
    corners = [sample.getpixel(p) for p in ((0,0),(w-1,0),(0,h-1),(w-1,h-1))]
    if any(max(channel) - min(channel) > 20 for channel in zip(*corners)):
        return None, corners[0]
    color = tuple(round(sum(channel)/4) for channel in zip(*corners))
    diff = ImageChops.difference(sample, Image.new("RGB", sample.size, color))
    r, g, b = diff.split()
    return ImageChops.lighter(r, ImageChops.lighter(g,b)).point(lambda v: 255 if v > 20 else 0), color


def grid_edges(projection, length):
    # Only internal bands of empty background separate drawings.
    bands = [(value, list(items)) for value, items in groupby(range(len(projection)), key=projection.__getitem__)]
    edges = [0]
    for value, run in bands[1:-1]:
        if not value and len(run) >= 2:
            edges.append(round((run[0]+run[-1]+1)*length/(2*len(projection))))
    return [*edges, length]


def sheet_boxes(layout, image):
    size = image.size
    actual = {**layout, "canvas": size}
    panels = [(p["id"], panel_bounds(actual,p)) for p in layout["panels"]]
    mask, _ = plain_background_mask(image)
    if mask is not None:
        px, py = mask.getprojection()
        xs, ys = grid_edges(px, image.width), grid_edges(py, image.height)
        if (len(xs)-1)*(len(ys)-1) == len(panels):
            cells = [(x,y,r,b) for y,b in zip(ys,ys[1:]) for x,r in zip(xs,xs[1:])]
            planned_rows = sorted(set(box[1] for _,box in panels))
            if len(planned_rows) == len(ys)-1 and all(sum(box[1] == y for _,box in panels) == len(xs)-1 for y in planned_rows):
                panels = sorted(panels, key=lambda item:(item[1][1],item[1][0]))
            return dict(zip((key for key,_ in panels), cells))
    # Include the outer margins of a row. Unguided renders can extend beyond the guide rectangles.
    if panels and len({(box[1],box[3]) for _,box in panels}) == 1:
        ordered = sorted(panels, key=lambda p:p[1][0])
        # A generated row may shift relative to its guide. Prefer a clear gutter near each division.
        thumb = image.convert("RGB")
        thumb.thumbnail((640,128))
        def is_gutter(x):
            return max(hi-lo for lo,hi in thumb.crop((x,0,x+1,thumb.height)).getextrema()) < 22
        clear = [is_gutter(x) for x in range(thumb.width)]
        edges = [0]
        for i,(a,b) in enumerate(zip(ordered,ordered[1:]),1):
            planned = (a[1][2]+b[1][0])//2
            x = round(planned*thumb.width/size[0])
            radius = max(1, round(thumb.width/len(ordered)*0.42))
            low = max(1, x-radius, round((i-0.5)*thumb.width/len(ordered)))
            high = min(thumb.width-1, x+radius+1, round((i+0.5)*thumb.width/len(ordered)))
            gaps = [j for j in range(low, high) if all(clear[j-1:j+2])]
            edge = round(min(gaps,key=lambda j:abs(j-x))*size[0]/thumb.width) if gaps else planned
            edges.append(edge if edges[-1]<edge<size[0] else planned)
        edges.append(size[0])
        return {key:(edges[i],0,edges[i+1],size[1]) for i,(key,_) in enumerate(ordered)}
    return dict(panels)


def drawing_bounds(tile):
    mask, color = plain_background_mask(tile)
    bounds = mask.getbbox() if mask else None
    if bounds:
        # Include near-white outlines and the sampling footprint at each edge.
        bounds = tuple(round((n+d)*size/scale) for n,d,size,scale in
                       zip(bounds,(-2,-2,2,2),tile.size*2,mask.size*2))
        bounds = (max(0,bounds[0]), max(0,bounds[1]), min(tile.width,bounds[2]), min(tile.height,bounds[3]))
    return bounds, color


def split_sheet(result, boxes, size):
    image, record = result
    outputs = {}
    for key, box in boxes.items():
        tile = image.crop(box)
        bounds, color = drawing_bounds(tile)
        target = (auto_view_size(key, size["body_height"], "qwen") if size["mode"] == "auto" else
                  (size["manual_width"], size["manual_height"]))
        canvas = Image.new("RGB", target, color)
        limits = tuple(max(1,round(n*.90)) for n in target) if bounds else target
        art = ImageOps.contain(tile.crop(bounds) if bounds else tile, limits, Image.Resampling.LANCZOS)
        canvas.paste(art, ((canvas.width-art.width)//2,(canvas.height-art.height)//2))
        outputs[key] = canvas, record
    return outputs


def sheet_outputs(state):
    if not state.get("sheet"):
        return state["images"]
    original, record = state["sheet"]
    changed = set(state.get("replaced", ()))
    combined = original.copy() if changed else original
    extra = {}
    for key,box in state["sheet_boxes"].items():
        if key in changed:
            w, h = box[2]-box[0], box[3]-box[1]
            replacement = state["images"][key][0]
            bounds, color = drawing_bounds(original.crop(box))
            source, _ = drawing_bounds(replacement)
            if bounds and source:
                tile = Image.new("RGB", (w,h), color)
                x,y,r,b = bounds
                art = ImageOps.contain(replacement.crop(source), (r-x,b-y), Image.Resampling.LANCZOS)
                tile.paste(art, ((x+r-art.width)//2,(y+b-art.height)//2))
            else:
                tile = ImageOps.pad(replacement, (w,h), color=color)
            combined.paste(tile, box)
            changed.remove(key)
    for key in changed:
        extra[key] = state["images"][key]
    return {"sheet": (combined, {} if state.get("replaced") else record), **extra}


def render_summary(steps, sampler, scheduler, cfg, lang):
    label = "Settings · Steps" if lang == "en" else "設定 · ステップ"
    steps = "—" if steps is None else f"{steps:g}"
    cfg = "—" if cfg is None else f"{cfg:g}"
    return escape(f"{label} {steps} · CFG {cfg} · {sampler} / {scheduler}")


def render_activity(state, lang):
    import psutil
    from backend.memory_management import get_torch_device
    from modules import progress, shared
    run = (state or {}).get("run", {})
    task = run.get("task")
    if not task or progress.current_task != task:
        return "Queued" if lang == "en" else "キュー待ち"
    done, total = shared.state.sampling_step, shared.state.sampling_steps
    phase = (f"{done}/{total} steps" if lang == "en" else f"{done}/{total} ステップ") if total else (
        "Preparing" if lang == "en" else "準備中")
    seconds = int(monotonic() - run["started"])
    return escape(f"{phase} · {seconds}s · {get_torch_device()} · CPU {psutil.cpu_percent():g}%")


FORGE_PROFILE = "Forge · qwen21"
FORGE_PROFILES = {FORGE_PROFILE: "qwen21", "Forge · klein": "klein"}
KLEIN_PRESET = "Klein 9B FP8 · 8 steps"
# Forge registers the filename stem as a checkpoint alias, including in subfolders.
KLEIN_DEFAULTS = {
    "arch": "klein",
    "checkpoint": "flux-2-klein-9b-fp8",
    "modules": ["qwen_3_8b_fp8mixed.safetensors", "full_encoder_small_decoder.safetensors"],
    "render": {"txt2img_steps": 8, "txt2img_cfg_scale": 1.0,
               "txt2img_sampling": "Euler", "txt2img_scheduler": "Beta"},
}
PROFILE_OPTION = "forge_character_sheet_qwen_profiles"
PROFILE_PARAMS = {
    "txt2img_steps": "step", "txt2img_sampling": "sampler", "txt2img_scheduler": "scheduler",
    "txt2img_cfg_scale": "cfg", "txt2img_distilled_cfg_scale": "dcfg",
    "txt2img_width": "width", "txt2img_height": "height",
}
PROFILE_HOST = ("forge_ui_preset", "setting_sd_model_checkpoint", "setting_sd_modules",
                *PROFILE_PARAMS, "txt2img_seed")


def user_profiles():
    try:
        from modules import shared
    except ImportError:  # Standalone editor and compiler tests have no Forge host.
        return {}
    return getattr(shared.opts, PROFILE_OPTION, {})


def profile_choices():
    return list(dict.fromkeys([*FORGE_PROFILES, KLEIN_PRESET, *user_profiles()]))


def can_delete_profile(name):
    return name not in FORGE_PROFILES and name in user_profiles()


def default_profile():
    try:
        from modules import shared
    except ImportError:
        return FORGE_PROFILE
    chosen = getattr(shared.opts, "forge_character_sheet_default_profile", FORGE_PROFILE)
    return chosen if chosen in profile_choices() else FORGE_PROFILE


def set_default_profile(name, lang):
    from modules import shared
    if name not in profile_choices():
        raise gr.Error("Select a preset." if lang == "en" else "プリセットを選んでください。")
    shared.opts.set("forge_character_sheet_default_profile", name)
    shared.opts.save(shared.config_filename)
    gr.Info("Default preset saved." if lang == "en" else "標準の生成プリセットを保存しました。")


def model_sampling(checkpoint, steps, cfg):
    filename = str(checkpoint or "").replace("\\", "/").rsplit("/", 1)[-1]
    return (8, 1.0) if "turbo" in filename.lower() else (steps, cfg)


def delete_profile(name, lang, confirmed):
    from modules import shared
    if not confirmed:
        return gr.skip(), gr.skip()
    profiles = dict(user_profiles())
    if not can_delete_profile(name):
        raise gr.Error("Select a saved preset." if lang == "en" else "保存済みのプリセットを選んでください。")
    del profiles[name]
    shared.opts.set(PROFILE_OPTION, profiles)
    if name != KLEIN_PRESET and getattr(shared.opts, "forge_character_sheet_default_profile", FORGE_PROFILE) == name:
        shared.opts.set("forge_character_sheet_default_profile", FORGE_PROFILE)
    shared.opts.save(shared.config_filename)
    selection = KLEIN_PRESET if name == KLEIN_PRESET else default_profile()
    return gr.update(choices=profile_choices(), value=selection), gr.update(interactive=can_delete_profile(selection))


def bind_profiles_if_ready(sources):
    if "_profile_controls" not in sources or not all(k in sources for k in PROFILE_HOST):
        return
    profile, apply, name_field, save, remove, language, steps, cfg = sources.pop("_profile_controls")
    fields = [sources[key] for key in PROFILE_HOST]
    # Quicksettings are built after extension tabs and reconstructed on a UI reload.
    for key in PROFILE_HOST[:3]:
        sources.pop(key)
    def save_current(selected, name, lang, sheet_steps, sheet_cfg, arch, checkpoint, modules, *render):
        from modules import shared, sd_models
        name = (name or "").strip() or selected
        if arch not in FORGE_PROFILES.values() or not checkpoint:
            raise gr.Error("Select qwen21 or klein and a checkpoint in Forge." if lang == "en" else "Forge上部でqwen21またはkleinとチェックポイントを選んでください。")
        if not name or name in FORGE_PROFILES or (name != selected and name in profile_choices()):
            raise gr.Error("Enter a new name, or select the preset to update." if lang == "en" else "新しい名前を入力するか、上書きするプリセットを選んでください。")
        if sheet_steps is None or sheet_cfg is None:
            raise gr.Error("Enter steps and CFG." if lang == "en" else "ステップ数とCFGを入力してください。")
        info = sd_models.checkpoint_aliases.get(checkpoint)
        if info is None:
            raise gr.Error("Checkpoint unavailable." if lang == "en" else "チェックポイントが見つかりません。")
        record = dict(arch=arch, checkpoint=info.name, modules=list(modules or []), render=dict(zip(PROFILE_HOST[3:], render, strict=True)))
        record["render"].update(txt2img_steps=sheet_steps, txt2img_cfg_scale=sheet_cfg)
        profiles = {**user_profiles(), name: record}
        shared.opts.set(PROFILE_OPTION, profiles)
        shared.opts.save(shared.config_filename)
        return gr.update(choices=profile_choices(), value=name), "", gr.update(interactive=True)

    def apply_current(name, lang, arch, host_steps, host_cfg):
        from modules import shared, sd_models
        from modules_forge import main_entry as host
        native = name in FORGE_PROFILES
        record = user_profiles().get(name, KLEIN_DEFAULTS if name == KLEIN_PRESET else None)
        if not native and not record:
            raise gr.Error("Select a saved preset." if lang == "en" else "保存済みのプリセットを選んでください。")
        target = FORGE_PROFILES[name] if native else record.get("arch", "qwen21")
        if target not in FORGE_PROFILES.values() or target not in [value for _, value in fields[0].choices]:
            raise gr.Error(f"{target} is unavailable in Forge.")
        if native:
            checkpoint = getattr(shared.opts, f"forge_checkpoint_{target}")
            if arch != target:
                pair = model_sampling(checkpoint, getattr(shared.opts, f"{target}_t2i_step", None) or host_steps,
                                      getattr(shared.opts, f"{target}_t2i_cfg", host_cfg))
                return [target, *[gr.skip() for _ in fields[1:]], *pair]
            checkpoint = checkpoint or shared.opts.sd_model_checkpoint
            modules = [Path(v).name for v in getattr(shared.opts, f"forge_additional_modules_{target}")]
            render = []
            for field, suffix in PROFILE_PARAMS.items():
                value = getattr(shared.opts, f"{target}_t2i_{suffix}", None)
                if value is None or (suffix in ("step", "width", "height") and value == 0):
                    value = gr.skip()
                render.append(value)
        else:
            checkpoint = record["checkpoint"]
            modules = [Path(v).name for v in record["modules"]]
            render = [record["render"].get(key, gr.skip()) for key in PROFILE_PARAMS]
        missing = [checkpoint] if checkpoint not in sd_models.checkpoint_aliases else []
        missing.extend(v for v in modules if v not in host.module_list)
        if missing:
            detail = escape(", ".join(map(str, missing)))
            raise gr.Error(f"Missing in Forge: {detail}. Select your files in Forge and save the preset."
                           if lang == "en" else f"Forge に見つかりません: {detail}。使用するファイルを Forge 上部で選び、プリセットを保存してください。")
        info = sd_models.checkpoint_aliases[checkpoint]
        checkpoint = info.short_title if shared.opts.sd_checkpoint_dropdown_use_short else info.name
        if not native:
            # Forge recalls the target architecture's values in a second callback.
            # Keep that callback and the visible txt2img fields in sync.
            shared.opts.set(f"forge_checkpoint_{target}", checkpoint)
            shared.opts.set(f"forge_additional_modules_{target}", [host.module_list[v] for v in modules])
            for field, suffix in PROFILE_PARAMS.items():
                key = f"{target}_t2i_{suffix}"
                if field in record["render"] and key in shared.opts.data_labels:
                    shared.opts.set(key, record["render"][field])
        display = modules if shared.opts.sd_modules_dropdown_use_short else [host.module_map[v] for v in modules]
        if arch != target:
            host.dtype_change(getattr(shared.opts, f"forge_unet_storage_dtype_{target}"), target, save=False, refresh=False)
        modules_changed = host.modules_change(display, target, save=False, refresh=False)
        checkpoint_changed = host.checkpoint_change(checkpoint, target, save=False, refresh=False)
        if arch != target or modules_changed or checkpoint_changed:
            host.refresh_model_loading_parameters()
        shared.opts.save(shared.config_filename)
        seed = gr.skip() if native else record["render"].get("txt2img_seed", gr.skip())
        pair = (render[0], render[3])
        if native:
            pair = model_sampling(info.name, host_steps if isinstance(render[0], dict) else render[0],
                                  host_cfg if isinstance(render[3], dict) else render[3])
        return [target if arch != target else gr.skip(), checkpoint, display, *render, seed, *pair]
    host_values = [sources["txt2img_steps"], sources["txt2img_cfg_scale"]]
    def checkpoint_sampling(selected, checkpoint, host_steps, host_cfg, stored):
        from modules import sd_models
        if not checkpoint:
            return gr.skip(), gr.skip()
        manual = json.loads(stored or "null")
        if (isinstance(manual,list) and len(manual)==2 and type(manual[0]) is int
                and manual[0] >= 1 and type(manual[1]) in (float,int)):
            return manual
        info = sd_models.checkpoint_aliases.get(checkpoint)
        model = info.name if info else checkpoint
        record = user_profiles().get(selected)
        if record and record["checkpoint"] == model:
            return record["render"]["txt2img_steps"], record["render"]["txt2img_cfg_scale"]
        return model_sampling(model, host_steps, host_cfg)
    scratch = gr.Textbox(visible=False)
    gr.on([Context.root_block.load, fields[1].change], checkpoint_sampling, [profile, fields[1], *host_values,scratch],
          [steps, cfg], js="""(p,m,s,c) => [p,m,s,c,JSON.stringify(
              typeof forgeTurnaroundUI === 'undefined' ? null : forgeTurnaroundUI.preferences().sampling?.[m] || null)]""",
          queue=False, show_progress="hidden", api_name=False)
    gr.on([steps.input,cfg.input], None, [fields[1],profile,steps,cfg], [],
          js="(m,p,s,c) => m && s != null && c != null ? forgeTurnaroundUI.remember('sampling',[s,c],m) : []",
          queue=False, api_name=False)
    save.click(save_current, [profile, name_field, language, steps, cfg, *fields], [profile, name_field, remove],
               concurrency_id="forge_turnaround", api_name=False)
    def load_profile(name, lang, arch, host_steps, host_cfg):
        updates = apply_current(name, lang, arch, host_steps, host_cfg)
        checkpoint = updates[1]
        sampling = [checkpoint, *updates[-2:]] if isinstance(checkpoint, str) else None
        return updates, sampling

    # Remember the loaded pair before updating the checkpoint dropdown. Its change
    # handler then reads the new pair even when a previous session used 4 steps.
    updates, sampling = gr.State(), gr.JSON(visible=False)
    apply.click(load_profile, [profile, language, fields[0], *host_values], [updates, sampling],
                concurrency_id="forge_turnaround", show_progress="hidden", api_name=False).success(
                    lambda values, _: values, [updates, sampling], [*fields, steps, cfg],
                    js="""(_, pair) => {
                        if (pair) forgeTurnaroundUI.remember('sampling', pair.slice(1), pair[0]);
                        return [null, null];
                    }""", queue=False, show_progress="hidden", api_name=False)


def build_editor(sources, queued_image, selected_model, output_folder, stop):
    session = gr.State({"images": {}, "pending": None})
    def button(label, **kwargs):
        return gr.Button(label, size="sm", scale=0, min_width=0, **kwargs)

    # Values are compiler IDs. Changing the display language only changes labels.
    language = gr.Textbox(value="ja", elem_id="forge_qwen_locale_value", visible=True, container=False)
    readiness = gr.HTML(elem_id="forge_qwen_restored")
    menus = {}
    def menu(label, ids, japanese, english=None, *, elem_classes=(), **kwargs):
        labels = english or [v.replace("_", " ").capitalize() for v in ids]
        choices = {lang: list(zip(captions, ids, strict=True)) for lang, captions in (("ja", japanese), ("en", labels))}
        field = gr.Dropdown(choices["ja"], label=label, min_width=100,
                            elem_classes=["qwen-dropdown", *elem_classes], **kwargs)
        menus[field] = choices
        return field

    keys = [*EDITOR_VIEWS, *BODY_ANGLES]
    local = [*(NAMES[v] for v in EDITOR_VIEWS), *(v[0] for v in BODY_ANGLES.values())]
    names = [*TARGET_NAMES, "Body 45° left", "Body 45° right"]
    with gr.Row(elem_id="forge_qwen_bar"):
        view_sets = ["five", "detail", "head", "turnaround"]
        view_preset = menu("ビュープリセット", [*view_sets, "custom"],
                           ["標準5面", "全9面", "顔6面", "全身3面", "カスタム構成"],
                           ["Standard 5", "All 9", "Head 6", "Body 3", "Custom views"],
                           value="five", scale=0, elem_id="forge_qwen_view_presets")
        add = button("＋ ビューを追加")
        details = button("詳細設定")
        with gr.Column(min_width=140, elem_id="forge_qwen_monitor"):
            status = gr.HTML('<output aria-live="polite">待機中</output>', elem_id="forge_qwen_status")
            rendering = gr.HTML(elem_id="forge_qwen_render_summary")
            live = gr.HTML(elem_id="forge_qwen_live")
        generate = button("生成", variant="primary", elem_id="forge_qwen_generate")
        cancel = button("中断", elem_id="forge_qwen_stop")
    with gr.Row(elem_id="forge_qwen_images"):
        main = gr.Image(label="キャラクター参照", type="pil", sources=["upload","clipboard"],
                        elem_id="forge_qwen_reference", elem_classes="qwen-drop", min_width=0)
        with gr.Column(elem_id="forge_qwen_output", min_width=100):
            sheet_preview = gr.Image(elem_id="forge_qwen_sheet_preview", label="生成結果", show_label=False,
                                     interactive=False, visible=False, format="png", show_download_button=False)
            results = gr.Gallery(elem_id="forge_qwen_gallery", label="生成結果", show_label=False, columns=5, visible=False,
                                 min_width=100, allow_preview=False, object_fit="contain", format="png")
            gallery_map = gr.HTML(elem_id="forge_qwen_gallery_map")
        with gr.Column(visible=False, min_width=120) as pending:
            candidate = gr.Image(label="新しい候補", height=145, interactive=False)
            with gr.Row(elem_classes="qwen-actions"):
                accept = button("候補を採用")
                discard = button("候補を破棄")
    with gr.Row(elem_classes="qwen-tools"):
        retry_target = menu("対象ビュー", keys, local, names, value="body_back", scale=0, elem_id="forge_qwen_retry_target")
        edit_button = button("指示を編集")
        zoom = button("画像を拡大", elem_id="forge_qwen_zoom")
        single = button("このビューを再生成", variant="primary", elem_id="forge_qwen_retry")
        save_view = button("このビューを保存")
        save = button("シートを保存", elem_id="forge_qwen_save")
        rebuild = button("選択ビューを再合成", elem_id="forge_qwen_assemble", visible=False)
        auto = gr.Checkbox(elem_id="forge_qwen_auto", label="採用時に自動保存", value=True, min_width=0, container=False)
    with gr.Row(elem_classes="qwen-metadata"):
        gr.HTML('<label class="qwen-language"><span>表示言語</span> '
                '<select id="forge_turnaround_language"><option value="auto">自動</option>'
                '<option value="en">English</option><option value="ja">日本語</option></select></label>',
                elem_classes="qwen-fit")
        gr.HTML('<span id="forge_qwen_folder_info"></span>', elem_classes="qwen-destination")
    with gr.Accordion("ビュー・詳細設定", open=False) as settings:
        with gr.Tabs() as editor_tabs:
            with gr.Tab("ビュー", id="views"):
                views = gr.CheckboxGroup(CHOICES, value=list(EDITOR_PRESETS["five"]), label="生成するビュー",
                                         elem_id="forge_qwen_views")
                with gr.Row(elem_classes="qwen-actions"):
                    separate = gr.Checkbox(elem_id="forge_qwen_batch", label="ビュー別に生成", value=False, container=False)
                    layout = gr.Checkbox(elem_id="forge_qwen_layout", label="配置ガイドを使う", value=False, container=False)
                    combine = gr.Checkbox(elem_id="forge_qwen_combine", label="個別画像をシートにも合成", visible=False, container=False)
            with gr.Tab("追加参照", id="references"):
                extras = []
                with gr.Tabs():
                    for i in range(3):
                        with gr.Tab(f"参照 {i+1}"):
                            extras.extend([gr.Image(type="pil", label="追加の参照画像", sources=["upload","clipboard"],
                                                    height=180, elem_classes="qwen-drop"),
                                           menu("参照の役割", REFERENCE_ROLES,
                                                ("同じキャラクター","顔","頭部","衣装","衣装の前","衣装の後ろ","手","履物"),
                                                value="same_character", elem_classes=("qwen-role",))])
            with gr.Tab("描画設定", id="render"):
                with gr.Row(elem_classes=["qwen-actions","qwen-profile-controls"]):
                    profile = gr.Dropdown(choices=profile_choices(), value=default_profile(), label="生成プリセット",
                                          interactive=True, min_width=145, scale=0, elem_id="forge_qwen_profiles",
                                          elem_classes="qwen-dropdown")
                    preset = button("読み込む", elem_id="forge_qwen_preset")
                    button("標準にする").click(set_default_profile, [profile,language], [],
                                              concurrency_id="forge_turnaround", api_name=False)
                    remove = button("削除", elem_id="forge_qwen_delete_profile", interactive=can_delete_profile(default_profile()))
                    profile.change(lambda name: gr.update(interactive=can_delete_profile(name)),
                                   profile, remove, queue=False, show_progress="hidden", api_name=False)
                    remove.click(delete_profile, [profile, language, gr.Checkbox(value=False, visible=False)], [profile, remove],
                                 js="""(name, lang) => [name, lang, window.confirm(lang === 'en'
                                     ? 'Delete the saved settings for “' + name + '”?'
                                     : '「' + name + '」の保存設定を削除しますか？')]""",
                                 concurrency_id="forge_turnaround", show_progress="hidden", api_name=False)
                with gr.Row(elem_classes=["qwen-actions","qwen-profile-controls"]):
                    steps = gr.Number(value=8, precision=0, minimum=1, label="ステップ数", scale=0, min_width=90)
                    cfg = gr.Number(value=1, step=0.1, label="CFG", scale=0, min_width=90)
                    profile_name = gr.Textbox(label="保存名", lines=1, max_lines=1, min_width=145, scale=0,
                                              elem_id="forge_qwen_save_name")
                    store_profile = button("プリセットを保存", elem_id="forge_qwen_store_profile")
                sources["_profile_controls"] = (profile, preset, profile_name, store_profile, remove, language, steps, cfg)
                bind_profiles_if_ready(sources)
                with gr.Row():
                    clothing = menu("衣装の形", ["reference","pants","skirt_robe","none"],
                                    ["参照どおり","パンツ","スカート・ローブ","衣装なし"],
                                    ["As in reference","Pants","Skirt or robe","No clothing"], value="reference")
                    mode = gr.State("worn")
                    style = menu("画風", list(STYLE_PROMPTS), ["指定なし","アニメ","写真","写実絵画","半写実アニメ",
                                                          "油彩","水彩","ガッシュ","色鉛筆","3D"], value="none")
                with gr.Row():
                    hands = menu("手の状態", ["reference","bare","gloved"], ["参照どおり","素手","手袋"], value="reference")
                    feet = menu("足元の状態", ["reference","shod","unshod"], ["参照どおり","靴あり","靴なし"], value="reference")
                with gr.Row():
                    panel_height = gr.Number(value=1120, precision=0, label="自動配置の基準高", min_width=90)
                    manual = gr.Checkbox(label="サイズを手動で指定", min_width=110)
                    width = gr.Number(value=880, precision=0, label="幅", interactive=False, min_width=75)
                    height = gr.Number(value=1184, precision=0, label="高さ", interactive=False, min_width=75)
                manual.change(lambda v: (gr.update(interactive=v), gr.update(interactive=v)), manual, [width,height],
                              queue=False, api_name=False)
            with gr.Tab("プロンプト", id="prompts"):
                edits, parts = gr.State({}), gr.State({})
                with gr.Tabs():
                    with gr.Tab("ビュー別"):
                        target = menu("編集するビュー", keys, local, names, value="body_back")
                        def base_text(key, clothing, mode, hands, feet, current):
                            if key in BODY_ANGLES:
                                return current.get(key, angle_instruction(key))
                            return current.get(key, _view_instruction(dict(clothing_type=clothing, clothing_mode=mode,
                                               hand_state=hands, footwear_state=feet), key)[1])
                        base_fields = [target, clothing, mode, hands, feet]
                        text = gr.Textbox(value=base_text("body_back","reference","worn","reference","reference",{}),
                                          lines=3, max_lines=5, label="向きの基本指示")
                        gr.on(triggers=[c.change for c in [*base_fields, edits]], fn=base_text,
                              inputs=[*base_fields, edits], outputs=text, queue=False, api_name=False)
                        with gr.Row(elem_classes="qwen-actions"):
                            button("適用", elem_id="forge_qwen_apply").click(lambda k,v,e: {**e,k:v}, [target,text,edits], edits,
                                js="(k,v,e) => { forgeTurnaroundUI.remember('edits',v,k); return [k,v,e]; }", queue=False, api_name=False)
                            def reset_prompt(key, clothing, mode, hands, feet, current):
                                restored = {view: value for view, value in current.items() if view != key}
                                return restored, base_text(key, clothing, mode, hands, feet, restored)
                            button("基本指示を元に戻す", elem_id="forge_qwen_reset").click(
                                reset_prompt, [*base_fields, edits], [edits, text],
                                js="(...a) => { forgeTurnaroundUI.remember('edits',null,a[0]); return a; }", queue=False, api_name=False)
                    with gr.Tab("部位別"):
                        part = menu("部位", PART_IDS, ["頭・髪","顔","上半身の服","背面の服","下半身","手","履物","その他"],
                                    value=PART_IDS[0])
                        part_text = gr.Textbox(label="部位の追加指示", lines=3, max_lines=5)
                        part.change(lambda k,e: e.get(k,""), [part,parts], part_text, queue=False, api_name=False)
                        part_text.input(lambda k,v,e: {**e,k:v}, [part,part_text,parts], parts,
                            js="(k,v,e) => { forgeTurnaroundUI.remember('parts',v,k); return [k,v,e]; }", queue=False, api_name=False)
                    with gr.Tab("共通"):
                        extra_prompt = gr.Textbox(label="共通の追加指示・LoRA", lines=3, max_lines=5)
            with gr.Tab("配置と生成文") as preview_tab:
                preview = button("プレビューを更新")
                guide = gr.Image(label="配置ガイド", interactive=False, height=148)
                compiled = gr.Textbox(label="生成に使う全文", interactive=False, lines=3, max_lines=5)
    def show_section(section):
        return gr.update(open=True), gr.update(selected=section)

    for opener, section in [(add, "views"), (details, "render"), (edit_button, "prompts")]:
        opener.click(show_section, gr.State(section), [settings, editor_tabs], queue=False, api_name=False)

    def select_preset(key):
        if key == "custom":
            return gr.skip(), *show_section("views"), gr.skip(), gr.skip()
        views_update = list(EDITOR_PRESETS[key]) if key in view_sets else gr.skip()
        build_separately = key in INDIVIDUAL_PRESETS if key in view_sets else gr.skip()
        return views_update, gr.skip(), gr.skip(), build_separately, build_separately

    def preset_for(selected):
        return next((k for k in view_sets if set(EDITOR_PRESETS[k]) == set(selected)), "custom")

    view_preset.input(select_preset, view_preset, [views, settings, editor_tabs, separate, combine],
                      queue=False, api_name=False).success(
        None, [view_preset, separate, combine], [],
        js="""(p,b,c) => {
            if (p && p !== 'custom') {
                forgeTurnaroundUI.remember('batch', b);
                forgeTurnaroundUI.remember('combine', c);
            }
            return [];
        }""", queue=False, api_name=False)
    views.input(preset_for,
                views, view_preset, queue=False, api_name=False)
    inputs = [views,clothing,mode,hands,feet,layout,style,manual,width,height,panel_height,
              edits,parts,main,*extras]
    def preview_plan(state, batch, extra, *values):
        try:
            _, whole, _ = make_plan(*values, strict=False)
            items = make_plan(*values, separate=True, strict=False)[1] if batch else whole
        except StateValidationError as exc:
            raise gr.Error(str(exc)) from exc
        layout = whole[0]["layout"]
        if not batch and state.get("sheet_layout") == layout and state.get("sheet_boxes"):
            w,h = state["sheet"][0].size
            panels = []
            bounds = {}
            for panel in layout["panels"]:
                x,y,r,b = state["sheet_boxes"][panel["id"]]
                bounds[panel["id"]] = (x,y,r-x,b-y)
                panels.append({**panel, "rect":[x/w,y/h,(r-x)/w,(b-y)/h]})
            layout = {**layout,"canvas":[w,h],"panels":panels,"layout_version":"adaptive-1","artwork":artwork_placements(bounds)}
        return (render_layout_image(layout, clothing_mode=values[2]),
                "\n\n".join((item["prompt"]+"\n"+extra).strip() for item in items))
    gr.on([preview.click,preview_tab.select], preview_plan, [session,separate,extra_prompt,*inputs], [guide,compiled], api_name=False)
    separate.change(lambda v: (gr.update(visible=v),gr.update(visible=v)), separate, [combine,rebuild], queue=False, api_name=False)
    displayed_ids = gr.State([])
    def align_target(selected, clothing, key):
        ids = result_views(selected, clothing)
        if not ids or key in ids:
            return gr.skip(), gr.skip()
        return ids[0], ids[0]
    gr.on([views.change,clothing.change], align_target, [views,clothing,retry_target],
          [retry_target,target], queue=False, show_progress="hidden", api_name=False)
    def pick_result(ids, evt: gr.SelectData):
        if isinstance(evt.index,int) and 0 <= evt.index < len(ids) and ids[evt.index] in keys:
            return ids[evt.index], ids[evt.index]
        return gr.skip(), gr.skip()
    results.select(pick_result, displayed_ids, [retry_target,target], queue=False, api_name=False)
    def focus_view(key, ids):
        return key, gr.update(selected_index=ids.index(key) if key in ids else None)
    target.input(focus_view, [target,displayed_ids], [retry_target,results], queue=False, show_progress="hidden", api_name=False)
    retry_target.input(focus_view, [retry_target,displayed_ids], [target,results], queue=False, show_progress="hidden", api_name=False)
    zoom_index = gr.Number(visible=False)
    def selected_index(state, ids, key, lang):
        if key not in ids or key not in state["images"]:
            raise gr.Error("Generate this view first." if lang == "en" else "先にこのビューを生成してください。")
        return ids.index(key)
    zoom.click(selected_index, [session,displayed_ids,retry_target,language], zoom_index, queue=False, show_progress="hidden",
               api_name=False).success(fn=None, inputs=zoom_index, js="i => forgeTurnaroundUI.zoom(i)", api_name=False)
    def localize(lang, *values):
        return [gr.update(choices=menus[field][lang], value=value) for field,value in zip(menus,values,strict=True)]
    fields = list(menus)
    language.input(localize, [language,*fields], fields, queue=False, api_name=False)
    preferences = dict(views=views, batch=separate, guide=layout, combine=combine, autosave=auto,
                       clothing=clothing, hands=hands, feet=feet, style=style,
                       manual=manual, width=width, height=height, panel_height=panel_height,
                       target=retry_target, part=part, extra_prompt=extra_prompt,
                       **{f"role{i}":field for i,field in enumerate(extras[1::2])})
    for key, field in preferences.items():
        trigger = field.change if key in ("views","target") else field.input
        trigger(None, field, [], js=f"v => forgeTurnaroundUI.remember('{key}',v)", queue=False, api_name=False)
    def restore_settings(raw, lang):
        prefs = json.loads(raw or "{}")
        if not isinstance(prefs,dict):
            prefs = {}
        lang = "en" if lang == "en" else "ja"
        saved_views = prefs.get("views")
        selected = list(EDITOR_PRESETS["five"])
        if isinstance(saved_views, list):
            restored_views = [v for v in EDITOR_VIEWS if v in saved_views]
            if restored_views or not saved_views:
                selected = restored_views
        selected_preset = preset_for(selected)
        if selected_preset in view_sets:
            individual = selected_preset in INDIVIDUAL_PRESETS
            prefs.setdefault("batch", individual)
            prefs.setdefault("combine", individual)
        restored = []
        for key, field in preferences.items():
            value = prefs.get(key)
            if key == "views":
                value = selected
            elif field in menus:
                if value not in [v for _,v in field.choices]:
                    value = field.value
                restored.append(gr.update(choices=menus[field][lang], value=value))
                continue
            elif isinstance(field,gr.Number) and type(value) not in (int,float):
                value = None
            elif isinstance(field,gr.Checkbox) and not isinstance(value,bool):
                value = None
            restored.append(gr.skip() if value is None else value)
        name = prefs.get("profile")
        def texts(key, allowed):
            data = prefs.get(key)
            return {k:v for k,v in data.items() if k in allowed and isinstance(v,str)} if isinstance(data,dict) else {}
        restored_parts = texts("parts",PART_IDS)
        restored_edits = texts("edits",keys)
        target_key = prefs.get("target") if prefs.get("target") in keys else "body_back"
        base = [prefs.get("clothing",clothing.value), mode.value,
                prefs.get("hands",hands.value), prefs.get("feet",feet.value)]
        return [*restored,gr.update(choices=menus[view_preset][lang], value=selected_preset),
                gr.update(choices=profile_choices(),value=name if name in profile_choices() else default_profile()),
                restored_edits,restored_parts,gr.update(choices=menus[target][lang], value=target_key),
                restored_parts.get(prefs.get("part",PART_IDS[0]),""),
                base_text(target_key,*base,restored_edits),lang,'<i data-qwen-restored></i>']
    pref_source = gr.Textbox(visible=False)
    Context.root_block.load(restore_settings, [pref_source, language],
                            [*preferences.values(),view_preset,profile,edits,parts,target,part_text,text,language,readiness],
                            js="(_, lang) => typeof forgeTurnaroundUI === 'undefined' ? ['{}', lang] : "
                               "[JSON.stringify(forgeTurnaroundUI.preferences()), forgeTurnaroundUI.language()]",
                            queue=False, show_progress="hidden",api_name=False)
    profile.change(None,profile,[],js="p => forgeTurnaroundUI.remember('profile',p)",queue=False,api_name=False)
    defaults = [8,"Euler","Simple",1,3,"",-1]
    params = [sources[k] if k in sources else gr.State(d) for k,d in zip(RENDER_IDS,defaults)]
    params[0], params[3] = steps, cfg
    summary_inputs = [*params[:4],language]
    gr.on([Context.root_block.load, *(c.change for c in summary_inputs if not isinstance(c,gr.State))],
          render_summary, summary_inputs, rendering, queue=False, show_progress="hidden", api_name=False)
    timer = gr.Timer(1, active=False)
    timer.tick(render_activity, [session,language], live, queue=False, show_progress="hidden", api_name=False)
    batch_progress = gr.Number(visible=False)
    outputs = [session,candidate,pending,status,timer,batch_progress]
    def refresh_results(selected, clothing, state, key, guided, manual_size, w, h, body_height):
        selection = result_views(selected, clothing)
        ids = list(selection)
        for extra, selected_for_extra in state.get("extra_selection", {}).items():
            if selected_for_extra == selected and extra not in ids:
                ids.append(extra)
        boxes = state.get("gallery_boxes", {})
        visible = visible_outputs(state, ids, sheet_ids=selection)
        available = state["images"] if "sheet" in visible else visible
        ids = [view for view in ids if view in available]
        if "assembled" in visible:
            boxes = state["assembled_boxes"]
        elif "sheet" in visible:
            boxes = state["sheet_boxes"]
        sheet = visible.get("sheet", visible.get("assembled", (None,)))[0]
        if ids and sheet is None and set(ids) != set(boxes) and all(k in NAMES for k in ids):
            # Use the generation plan for pending slots, including mixed and manual layouts.
            draft = json.loads(DEFAULT_V12_STATE_JSON)
            draft.update(views=ids, clothing_type=clothing)
            try:
                apply_render_size(draft["size"], manual_size, w, h, body_height)
                planned = compile_output_plan_v13(effective_state(draft), strict=False, use_layout_image=guided)
                plan_layout = planned["items"][0]["layout"]
                boxes = {p["id"]:panel_bounds(plan_layout,p) for p in plan_layout["panels"]}
            except StateValidationError:
                boxes = {}
        cells = [boxes.get(k) for k in ids]
        cards = [(state["images"][k][0], NAMES[k] if k in NAMES else BODY_ANGLES[k][0]) for k in ids]
        if sheet is None and not all(cells):
            cols = 3 if ids and all(k.startswith("face_") for k in ids) else min(5,max(1,len(ids)))
            cells = [(i%cols,i//cols,i%cols+1,i//cols+1) for i in range(len(ids))]
        attrs = f'data-qwen-cells="{escape(json.dumps(cells), quote=True)}" data-sheet="{int(sheet is not None)}"'
        return (ids, gr.update(value=cards,visible=bool(cards),selected_index=ids.index(key) if key in ids else None),
                gr.update(value=sheet,visible=sheet is not None), f"<span {attrs}></span>")
    geometry_fields = [layout,manual,width,height,panel_height]
    refresh = dict(fn=refresh_results, inputs=[views,clothing,session,retry_target,*geometry_fields],
                   outputs=[displayed_ids,results,sheet_preview,gallery_map], show_progress="hidden", api_name=False)
    gr.on([Context.root_block.load,views.change,clothing.change,batch_progress.change,*(c.change for c in geometry_fields)],
          trigger_mode="always_last", **refresh)
    def status_html(message, progress=None):
        meter = ""
        if progress:
            done, total = progress
            meter = f'<progress value="{done}" max="{total}" aria-label="{done}/{total}"></progress>'
        return f'<output aria-live="polite" data-message="{escape(message, quote=True)}">{escape(message)}</output>{meter}'

    def update(state, message, progress=None, running=False):
        choice = state.get("pending")
        status_text = status_html(message, progress)
        if running:
            status_text += '<span class="qwen-running"></span>'
        elif state.get("last_render") and progress:
            last = state["last_render"]
            status_text += f'<small>{last["width"]}×{last["height"]} · Steps {last["steps"]:g} · CFG {last["cfg"]:g} · {last["elapsed"]}s</small>'
        return (state, choice[1][0] if choice else None,
                gr.update(visible=bool(choice)), status_text, gr.update(active=running),
                monotonic() if running and progress and progress[0] else gr.skip())
    def reset():
        return update({"images":{},"pending":None}, "")
    main.change(reset, outputs=outputs, concurrency_id="forge_turnaround", api_name=False).then(**refresh)
    def handler(only):
        def run(state, key, batch, merge, autosave, extra, *args):
            values = list(args[:len(inputs)])
            steps,sampler,scheduler,cfg,shift,negative,seed = args[len(inputs):]
            if steps is None or cfg is None:
                raise gr.Error("Enter steps and CFG / ステップ数とCFGを入力してください。")
            if state.get("pending"):
                raise gr.Error("先に候補を採用または破棄してください。")
            selected = values[0]
            if only:
                values[0] = [key]
            try:
                saved, items, refs = make_plan(*values, separate=only or batch)
            except StateValidationError as exc:
                raise gr.Error(str(exc)) from exc
            model = selected_model()
            if not model:
                raise gr.Error("Select Qwen Image 2.1 or FLUX.2 Klein in Forge.")
            if only and key not in selected:
                state.setdefault("extra_selection", {})[key] = list(selected)
            batch_layout = None
            batch_boxes = {}
            if batch and not only:
                try:
                    batch_layout = make_plan(*values)[1][0]["layout"]
                    batch_boxes = {p["id"]:panel_bounds(batch_layout,p) for p in batch_layout["panels"]}
                except StateValidationError as exc:
                    if exc.code != "size_limit":
                        raise
                    if merge:
                        yield update(state, "シートのサイズが上限を超えています。基準高を下げるか、合成をオフにしてください。")
                        return
            run_state = state["run"] = {"stop":False,"task":None,"started":monotonic()}
            new_batch = not only
            for item in items:
                if run_state["stop"]:
                    break
                name = item["view_id"]
                run_state["task"] = None
                yield update(state, f"{item['index']} / {len(items)} · {NAMES.get(name, BODY_ANGLES.get(name, ('シート',))[0])}",
                             (item['index'] - 1, len(items)), running=True)
                render = dict(width=item["width"],height=item["height"],steps=steps,sampler=sampler,
                              scheduler=scheduler,cfg=cfg,shift=shift,negative=negative,
                              references=ordered_images(item,refs,saved["clothing_mode"]))
                prompt = (item["prompt"]+"\n"+extra).strip()
                prior = state["images"].get(name)
                use_seed = prior[1]["seed"] if only and prior and str(seed).strip() in ("-1", "", "None") else seed
                try:
                    result = queued_image(prompt,render,use_seed,model,run_state)
                except Exception as exc:
                    yield update(state,str(exc))
                    return
                state["last_render"] = dict(width=result[0].width,height=result[0].height,
                                            steps=result[1].get("steps",steps), cfg=result[1].get("cfg",cfg),
                                            elapsed=round(monotonic()-run_state["started"]))
                if new_batch:
                    state["images"] = {}
                    state.pop("extra_selection",None)
                    state.pop("sheet",None)
                    state.pop("sheet_layout",None)
                    state.pop("sheet_boxes",None)
                    state["gallery_boxes"] = batch_boxes if batch else {}
                    state.pop("replaced",None)
                    new_batch = False
                if only and prior:
                    state["pending"] = (name,result)
                else:
                    if name == "sheet":
                        boxes = sheet_boxes(item["layout"], result[0])
                        images = split_sheet(result, boxes, saved["size"])
                        state.update(sheet=result, sheet_layout=item["layout"], sheet_boxes=boxes,
                                     gallery_boxes=boxes, images=images)
                    else:
                        state["images"][name] = result
                        if only and state.get("sheet"):
                            state.setdefault("replaced",set()).add(name)
                    if only:
                        state["images"].pop("assembled",None)
                    if autosave:
                        try:
                            save_outputs({name: result}, output_folder())
                        except OSError as exc:
                            yield update(state, f"自動保存できませんでした。 {exc}")
                            return
            if not only and batch and merge and not run_state["stop"]:
                sheet = assemble(batch_layout, state["images"])
                state["images"]["assembled"] = (sheet,{})
                state["assembled_boxes"] = batch_boxes
                if autosave:
                    try:
                        save_outputs({"assembled": (sheet, {})}, output_folder())
                    except OSError as exc:
                        yield update(state, f"自動保存できませんでした。 {exc}")
                        return
            count = len(items[0]["layout"]["panels"]) if not only and not batch else len(items)
            yield update(state,"中断" if run_state["stop"] else "候補を確認" if state["pending"] else f"完了 {count}/{count}",
                         None if run_state["stop"] else (count, count))
        return run
    queue = dict(concurrency_id="forge_turnaround", concurrency_limit=1, api_name=False)
    for action, only in [(generate,False),(single,True)]:
        action.click(handler(only), [session,retry_target,separate,combine,auto,extra_prompt,*inputs,*params], outputs,
                     show_progress="hidden", **queue).then(**refresh)
    def rebuild_sheet(state, autosave, *settings):
        try:
            _, items, _ = make_plan(*settings, strict=False)
        except StateValidationError as exc:
            raise gr.Error(str(exc)) from exc
        layout_info = items[0]["layout"]
        ids = [panel["id"] for panel in layout_info["panels"]]
        available = visible_outputs(state, ids, sheet_ids=ids)
        if "sheet" not in available and any(view not in available for view in ids):
            raise gr.Error("Generate every selected view before assembling the sheet.")
        result = (assemble(layout_info, state["images"]), {})
        state["images"]["assembled"] = result
        state["assembled_boxes"] = {p["id"]: panel_bounds(layout_info,p) for p in layout_info["panels"]}
        if autosave:
            save_outputs({"assembled": result}, output_folder())
        return update(state, "完了")
    rebuild.click(rebuild_sheet, [session, auto, *inputs], outputs, **queue).then(**refresh)
    cancel.click(stop,session,[],queue=False,api_name=False)
    def choose(state, keep, autosave):
        if state.get("pending"):
            key,result=state["pending"]
            if keep:
                if autosave:
                    save_outputs({key:result},output_folder())
                state["images"][key]=result
                if state.get("sheet"):
                    state.setdefault("replaced",set()).add(key)
                state["images"].pop("assembled",None)
            state["pending"]=None
        return update(state,"完了")
    for button, keep in [(accept,True),(discard,False)]:
        button.click(choose,[session,gr.State(keep),auto],outputs,**queue).then(**refresh)
    def save_selected(state, key, ids, lang):
        if key not in ids or key not in state["images"]:
            raise gr.Error("Generate this view first." if lang == "en" else "先にこのビューを生成してください。")
        return status_html(save_outputs({key: state["images"][key]}, output_folder()))
    save_view.click(save_selected, [session,retry_target,displayed_ids,language], status, **queue)
    def save_visible(state, ids, selected, clothing, lang):
        visible = visible_outputs(state, ids, sheet_ids=result_views(selected, clothing))
        if not visible:
            raise gr.Error("Generate a selected view first." if lang == "en" else "先に選択中のビューを生成してください。")
        return status_html(save_outputs(visible,output_folder()))
    save.click(save_visible,[session,displayed_ids,views,clothing,language],status,**queue)
    return main

