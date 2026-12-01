"""Forge Neo character-sheet tab and queued generation."""
import json
from contextlib import closing
from pathlib import Path
from uuid import uuid4

import gradio as gr

from modules import script_callbacks
from forge_turnaround import DEFAULTS, FACES, VIEWS, dimensions, load_sheet, new_sheet, prompt_for, save_face, save_sheet, view_prompt

PREFIX = "forge_turnaround"
FIELDS = ("common", "negative", "width", "height", "steps", "sampler", "scheduler", "cfg", "shift",
          "side", "side_extra", "back", "back_extra", "reuse_seed", *(v + "_extra" for v in FACES),
          "manual_render", "folder_name", "white_background", "save_grid")
RENDER_KEYS = ("width", "height", "steps", "sampler", "scheduler", "cfg", "shift")
SOURCE_IDS = ("txt2img_gallery", "generation_info_txt2img", "txt2img_prompt", "txt2img_neg_prompt",
              "txt2img_steps", "txt2img_sampling", "txt2img_scheduler", "txt2img_cfg_scale",
              "txt2img_distilled_cfg_scale", "txt2img_width", "txt2img_height")
source_components = {}


def remember(component, **kwargs):
    key = getattr(component, "elem_id", None)
    from forge_qwen_editor import PROFILE_HOST, bind_profiles_if_ready
    if key in SOURCE_IDS or key in PROFILE_HOST:
        source_components[key] = component
        bind_profiles_if_ready(source_components)


def selected_model():
    from modules import sd_models
    checkpoint = sd_models.model_data.forge_loading_parameters.get("checkpoint_info")
    return checkpoint.name if checkpoint else ""


def match_model(origin, model_hash=""):
    from modules import sd_models
    models = sd_models.checkpoints_list.values()
    if model_hash:
        matches = [m for m in models if model_hash in (m.shorthash, m.sha256, m.hash)]
        if len(matches) == 1:
            return matches[0].name
    matches = [m.name for m in models if origin and origin in m.ids]
    return matches[0] if len(matches) == 1 else None


def import_front(gallery, info, live_prompt, live_negative, steps, sampler, scheduler, cfg, shift, width, height, index, white_background=True):
    from modules import infotext_utils
    if not gallery or index < 0:
        raise gr.Error("生成結果から正面に使う画像を1枚選んでください。")
    job = json.loads(info or "{}")
    index = int(index)
    offset = index - job.get("index_of_first_image", 0)
    texts = job.get("infotexts") or []
    if offset < 0 or (texts and index >= len(texts)):
        raise gr.Error("グリッドや補助画像は選べません。生成画像を1枚選んでください。")
    image = infotext_utils.image_from_url_text(gallery[0])
    text = (texts[index] if texts else "") or image.info.get("parameters", "")
    parsed = infotext_utils.parse_generation_parameters(text, []) if text else {}
    def individual(key, fallback):
        seq = job.get(key) or []
        return seq[offset] if offset < len(seq) else fallback
    # Prefer the expanded per-image text. Parsing infotext can remove recognized styles.
    pos = individual("all_prompts", parsed.get("Prompt", live_prompt))
    neg = individual("all_negative_prompts", parsed.get("Negative prompt", live_negative))
    origin = job.get("sd_model_name") or parsed.get("Model", "")
    edits = dict(common=pos, negative=neg, width=int(parsed.get("Size-1") or job.get("width") or width or image.width),
                 height=int(parsed.get("Size-2") or job.get("height") or height or image.height),
                 steps=parsed.get("Steps", job.get("steps", steps)), sampler=parsed.get("Sampler") or job.get("sampler_name") or sampler,
                 scheduler=parsed.get("Schedule type", scheduler), cfg=parsed.get("CFG scale", job.get("cfg_scale", cfg)),
                 shift=parsed.get("Distilled CFG Scale", shift), side=DEFAULTS["side"], back=DEFAULTS["back"],
                 side_extra="", back_extra="", reuse_seed=True, white_background=white_background)
    for k in ("steps", "cfg", "shift"):
        edits[k] = float(edits[k])
    state = new_sheet(image, dict(info=text, prompt=pos, negative=neg, seed=individual("all_seeds", -1),
                                  render={k: edits[k] for k in RENDER_KEYS},
                                  model_hash=job.get("sd_model_hash") or parsed.get("Model hash", "")), origin)
    return show_loaded(state, edits, "正面を取り込みました。" if text else "生成情報の不足分は現在のtxt2img設定です。")


def show_loaded(state, edits, message):
    from modules import sd_models
    origin = state["original_model"]
    choices = sd_models.checkpoint_tiles()
    if edits.get("output_model"):
        model = match_model(edits["output_model"])
    else:
        model = match_model(origin, state["records"]["front"].get("model_hash"))
    if not model:
        message += " モデルを特定できません。横・背面の生成モデルを選んでください。"
    front = state["records"]["front"]
    manual = edits.get("manual_render", "render" not in front)
    front.setdefault("render", {k: edits[k] for k in RENDER_KEYS})
    values = dict(edits, manual_render=manual, white_background=edits.get("white_background", False),
                  save_grid=edits.get("save_grid", True))
    for k in RENDER_KEYS:
        values[k] = gr.update(value=edits[k] if manual else front["render"][k], interactive=manual)
    return [state, *(state["images"].get(v) for v in VIEWS), None, gr.update(visible=False),
            *(values.get(k, "") for k in FIELDS), front["prompt"],
            *(state["images"].get(v) for v in FACES),
            gr.update(choices=choices, value=model), message]


def switch_render(state, manual, *current):
    if not state:
        return [gr.update(interactive=manual) for _ in RENDER_KEYS]
    if not manual:
        state["manual_values"] = dict(zip(RENDER_KEYS, current))
    source = state.get("manual_values") if manual else state["records"]["front"]["render"]
    return [gr.update(value=source[key], interactive=manual) if source else gr.update(interactive=manual)
            for key in RENDER_KEYS]


def sheet_edits(state, values):
    edits = dict(zip(FIELDS, values))
    if state and not edits.get("manual_render"):
        edits.update(state["records"]["front"].get("render", {}))
    return edits


def synthesize(prompt, edits, seed, expected):
    from modules import extra_networks, processing, shared
    if not expected or match_model(expected) != expected:
        raise ValueError("横・背面の生成モデルを選び直してください。")
    _, networks_data = extra_networks.parse_prompt(prompt)
    if networks_data.get("lora"):
        import networks
        names = [params.items[0] for params in networks_data["lora"]]
        def missing():
            return [name for name in names if name not in networks.available_networks and
                    name not in networks.available_network_aliases]
        if missing():
            networks.list_available_networks()
            if missing():
                raise ValueError("LoRA が見つかりません: " + ", ".join(missing()))
    width, height = dimensions(edits["width"], edits["height"])
    with closing(processing.StableDiffusionProcessingTxt2Img(
        prompt=prompt, negative_prompt=edits["negative"], styles=[], width=width, height=height,
        seed=seed, steps=int(edits["steps"]), cfg_scale=edits["cfg"], distilled_cfg_scale=edits["shift"],
        sampler_name=edits["sampler"], scheduler=edits["scheduler"], batch_size=1, n_iter=1,
        override_settings={"sd_model_checkpoint": expected} if expected != selected_model() else {},
        override_settings_restore_afterwards=True,
        outpath_samples=shared.opts.outdir_samples or shared.opts.outdir_txt2img_samples,
        outpath_grids=shared.opts.outdir_grids or shared.opts.outdir_txt2img_grids,
        do_not_save_grid=True, do_not_save_samples=True,
    )) as p:
        if "references" in edits:
            from forge_qwen_editor import process_qwen
            result = process_qwen(p, edits["references"], processing.process_images)
        else:
            result = processing.process_images(p)
        if shared.state.interrupted or shared.state.skipped or shared.state.stopping_generation or not result.images:
            raise ValueError("生成を中断しました。")
        idx = result.index_of_first_image
        record = dict(prompt=prompt, negative=edits["negative"], seed=result.all_seeds[0],
                      info=result.infotexts[idx], model=result.sd_model_name,
                      width=result.images[idx].width, height=result.images[idx].height,
                      steps=p.steps, sampler=p.sampler_name, scheduler=p.scheduler,
                      cfg=p.cfg_scale, shift=p.distilled_cfg_scale)
        return result.images[idx].copy(), record


def queued_image(prompt, edits, seed, model, run):
    from modules import call_queue, progress, shared
    from modules_forge import main_thread
    task = f"task({uuid4().hex})"
    run["task"] = task
    progress.add_task_to_queue(task)
    with call_queue.queue_lock:
        shared.state.begin(job=task)
        progress.start_task(task)
        try:
            if run["stop"]:
                raise ValueError("生成を中断しました。")
            result = main_thread.run_and_wait_result(synthesize, prompt, edits, seed, model)
            if result is None:
                raise ValueError(main_thread.last_exception or "生成に失敗しました。")
            return result
        finally:
            progress.finish_task(task)
            shared.state.end()
            shared.total_tqdm.clear()


def result_row(state, msg, changed_view=None):
    pending = state.get("candidate") if state else None
    pictures = state["images"] if state else {}
    return [state, pictures.get("side"), pictures.get("back"), pending[1] if pending else None,
            gr.update(visible=bool(pending)),
            *(pictures[v] if v == changed_view else gr.skip() for v in FACES), msg]


def generate(action, state, model, *values):
    if not state:
        raise gr.Error("先に正面画像を送ってください。")
    if state["candidate"]:
        raise gr.Error("先に候補を採用または破棄してください。")
    if not model:
        raise gr.Error("横・背面の生成モデルを選んでください。")
    edits = sheet_edits(state, values)
    views = [v for v in DEFAULTS if v not in state["images"]] if action == "fill" else [action]
    run = state["run"] = {"task": None, "stop": False}
    if not views:
        yield result_row(state, "横と背面は採用済みです。")
    for v in views:
        title = FACES[v][0] if v in FACES else ("横" if v == "side" else "背面")
        yield result_row(state, title + "を生成中…")
        try:
            seed = state["records"].get(v, {}).get("seed", -1) if edits["reuse_seed"] else -1
            image, record = queued_image(prompt_for(v, edits), edits, seed, model, run)
        except Exception as exc:
            yield result_row(state, f"{title}の生成を停止しました。{exc}")
            return
        if v in state["images"]:
            state["candidate"] = (v, image, record)
            msg = title + "の候補を比較してください。"
        else:
            state["images"][v] = image
            state["records"][v] = record
            msg = title + "を採用しました。"
        yield result_row(state, msg, v if not state["candidate"] else None)


def decide(state, adopt):
    if not state or not state["candidate"]:
        raise gr.Error("比較中の候補がありません。")
    v, image, record = state["candidate"]
    if adopt:
        state["images"][v] = image
        state["records"][v] = record
    state["candidate"] = None
    return result_row(state, "候補を採用しました。" if adopt else "候補を破棄しました。", v if adopt else None)


def stop(state):
    from modules import progress, shared
    run = (state or {}).get("run")
    if run:
        run["stop"] = True
        if run["task"] and progress.current_task == run["task"]:
            shared.state.interrupt()


def persist(state, model, options, *values):
    path = save_sheet(output_folder(), state, dict(sheet_edits(state, values), output_model=model), options)
    return f"採用中の画像と編集内容を保存しました。 {path.resolve()}"


def output_folder():
    from modules import shared
    custom = getattr(shared.opts, "forge_turnaround_folder", "").strip()
    if custom:
        return Path(custom).expanduser()
    return Path(shared.opts.outdir_samples or shared.opts.outdir_txt2img_samples)


def export_face(view, state, options, folder_name):
    try:
        path = save_face(output_folder(), state, view, options, folder_name)
    except (ValueError, OSError) as exc:
        return str(exc)
    return f"顔の画像を保存しました。 {path.resolve()}"


def folder_setting():
    from modules import shared
    from forge_qwen_editor import FORGE_PROFILE, PROFILE_OPTION
    shared.opts.add_option("forge_character_sheet_default_profile", shared.OptionInfo(FORGE_PROFILE, section=(None, "Character Sheet")))
    shared.opts.add_option(PROFILE_OPTION, shared.OptionInfo({}, section=(None, "Character Sheet")))
    shared.opts.add_option("forge_turnaround_folder", shared.OptionInfo(
        "", "Character Sheet output folder", component_args=shared.hide_dirs,
        section=("saving-paths", "Paths for Saving"), category_id="saving", restrict_api=True))


def autosave_result(row, model, values, options, changed):
    try:
        path = save_sheet(output_folder(), row[0], dict(sheet_edits(row[0], values), output_model=model), options, changed)
        row[-1] += f" 自動保存しました。 {path.resolve()}"
    except (OSError, ValueError) as exc:
        row[-1] += f" 自動保存できませんでした。 {exc}"
    return row


def run_view(action, state, model, auto, options, *values):
    previous = set(state["images"]) if state else set()
    for row in generate(action, state, model, *values):
        yield row
    # Save the full batch once, including a partial batch if a later view failed.
    changed = state["images"].keys() - previous
    if auto and changed:
        yield autosave_result(row, model, values, options, changed)


def accept_candidate(state, auto, model, options, *values):
    candidate = (state or {}).get("candidate")
    row = decide(state, True)
    return autosave_result(row, model, values, options, [candidate[0]]) if auto else row


def open_saved(paths):
    state, edits = load_sheet(paths)
    return show_loaded(state, edits, "保存した三面図を開きました。")


def build_tab():
    from forge_qwen_editor import FORGE_PROFILES, build_editor
    from modules import infotext_utils

    def import_reference(gallery, info, index):
        records = json.loads(info or "{}")
        if not gallery or index < records.get("index_of_first_image", 0):
            raise gr.Error("Select an individual txt2img image.")
        return infotext_utils.image_from_url_text(gallery[0])

    def sheet_model():
        from modules import shared
        return selected_model() if shared.opts.forge_preset in FORGE_PROFILES.values() else ""

    with gr.Blocks() as tab:
        reference = build_editor(source_components, queued_image, sheet_model, output_folder, stop)
        if all(k in source_components for k in SOURCE_IDS[:2]):
            send = gr.Button("選択画像を取り込む", elem_id=PREFIX+"_import")
            send.click(import_reference, [*(source_components[k] for k in SOURCE_IDS[:2]), gr.Number(value=-1, visible=False)],
                       reference, js="forgeTurnaroundSelection", concurrency_id=PREFIX, api_name=False).success(
                       fn=None, js="() => forgeTurnaroundOpen()", api_name=False)
    return [(tab, "キャラクターシート", PREFIX)]


script_callbacks.on_after_component(remember)
script_callbacks.on_ui_settings(folder_setting)
script_callbacks.on_ui_tabs(build_tab)
