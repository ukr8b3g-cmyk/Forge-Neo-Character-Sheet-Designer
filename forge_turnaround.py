"""Editable settings and PNG persistence for a three-view sheet."""
import json
from contextlib import ExitStack
from datetime import datetime
from itertools import count
from pathlib import Path, PureWindowsPath
from uuid import uuid4

from PIL import Image, ImageOps, PngImagePlugin

VIEWS = ("front", "side", "back")
DEFAULTS = {
    "side": "Show one standing character in a full-body side profile. The face, torso and feet point toward the left edge of the image. Keep the entire figure visible from head to toe.",
    "back": "Show one standing character directly from behind. Show the back of the head, the back of the outfit and the heels. The head faces straight away from the viewer. Keep the entire figure visible from head to toe.",
}

# Directions refer to the image as seen by the viewer.
FACES = {
    "face_front": ("正面の顔", "Face straight toward the viewer."),
    "face_left_three_quarter": ("画面左へ斜め", "Turn the face 45 degrees toward the left edge of the image, both eyes visible."),
    "face_right_three_quarter": ("画面右へ斜め", "Turn the face 45 degrees toward the right edge of the image, both eyes visible."),
    "face_left_profile": ("画面左へ真横", "Show a strict side profile, nose pointing to the left edge of the image, only the near eye visible."),
    "face_right_profile": ("画面右へ真横", "Show a strict side profile, nose pointing to the right edge of the image, only the near eye visible."),
}


def prompt_for(view, edits):
    if view in FACES:
        base = "Show a single head-and-shoulders portrait. Include the top of the head and the shoulders. " + FACES[view][1]
    else:
        base = edits[view]
    return view_prompt(edits["common"], base, edits.get(view + "_extra", ""), edits.get("white_background", False))


def view_prompt(common, base, extra, white_background):
    background = "Use a plain, solid white background. Keep the space around the subject empty and evenly lit." if white_background else ""
    return "\n".join(text.strip() for text in (common, base, extra, background) if text.strip())


def new_sheet(image, info, original_model):
    return {"images": {"front": image.copy()}, "records": {"front": info},
            "original_model": original_model, "candidate": None}


def dimensions(width, height):
    if any(int(n) != n or n < 8 or n % 8 for n in (width, height)):
        raise ValueError("幅と高さは8の倍数で指定してください。")
    return int(width), int(height)


def write_view(path, state, view):
    metadata = PngImagePlugin.PngInfo()
    metadata.add_text("parameters", state["records"][view].get("info", ""))
    state["images"][view].save(path, format="PNG", pnginfo=metadata)


def create_save_folder(root, name):
    name = (name or "").strip()
    if not name:
        name = datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid4().hex[:8]
    if (name.endswith(".") or any(c in '<>:"/\\|?*' or ord(c) < 32 for c in name)
            or PureWindowsPath(name).is_reserved()):
        raise ValueError("フォルダー名には有効な名前を1つ入力してください。")
    for number in count(1):
        folder = root / (name if number == 1 else f"{name}-{number}")
        try:
            folder.mkdir()
        except FileExistsError:
            continue
        return folder


def save_face(root, state, view, options=(), folder_name=""):
    if view not in FACES or not state or view not in state["images"]:
        raise ValueError("先にこの顔を生成してください。")
    root = Path(root)
    with ExitStack() as rollback:
        if "folder" in options:
            root = create_save_folder(root, folder_name)
            rollback.callback(root.rmdir)
        target = root / (view + "-" + uuid4().hex[:12] + ".png")
        with target.open("xb") as file:
            rollback.callback(target.unlink)
            write_view(file, state, view)
        rollback.pop_all()
    return target


def save_sheet(root, state, edits, options=(), changed=None):
    if not state or "front" not in state["images"]:
        raise ValueError("正面の画像を選んでください。")
    width, height = dimensions(edits["width"], edits["height"])
    root = Path(root)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid4().hex[:8]
    grouped = "folder" in options
    folder = root
    prefix = "" if grouped else stamp + "-"
    with ExitStack() as rollback:
        if grouped:
            folder = create_save_folder(root, edits.get("folder_name"))
            rollback.callback(folder.rmdir)
        def create(name):
            path = folder / (prefix + name)
            file = path.open("xb")
            rollback.callback(path.unlink)
            return file
        pictures = state["images"]
        names = set(pictures) if grouped or "json" in options or changed is None else set(changed)
        for name in pictures:
            if name in names:
                with create(name + ".png") as file:
                    write_view(file, state, name)
                    last = Path(file.name)
        if edits.get("save_grid", True) and names.intersection(VIEWS) and all(name in pictures for name in VIEWS):
            canvas = Image.new("RGB", (width * 3, height), "white")
            for col, name in enumerate(VIEWS):
                tile = ImageOps.contain(pictures[name].convert("RGBA"), (width, height), Image.Resampling.LANCZOS)
                canvas.paste(tile, (col * width + (width - tile.width) // 2, (height - tile.height) // 2), tile)
            with create("sheet.png") as file:
                canvas.save(file, format="PNG")
                last = Path(file.name)
        if "json" in options:
            manifest = {"version": 1, "original_model": state["original_model"], "records": state["records"],
                        "files": {name: prefix + name + ".png" for name in pictures}, "edits": edits}
            with create("sheet.json") as file:
                file.write(json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8"))
                last = Path(file.name)
        rollback.pop_all()
    return folder if grouped else last


def load_sheet(paths):
    files = {Path(p).name: Path(p) for p in paths or []}
    manifests = [name for name in files if name == "sheet.json" or name.endswith("-sheet.json")]
    if len(manifests) != 1 or len(files) != len(paths or []):
        raise ValueError("再編集用JSONを1つと、対応するPNGを選んでください。")
    manifest, = manifests
    prefix = manifest[:-len("sheet.json")]
    doc = json.loads(files[manifest].read_text(encoding="utf-8"))
    if doc.get("version") != 1 or "front" not in doc["files"]:
        raise ValueError("このシート形式は読み込めません。")
    images = {}
    for view, filename in doc["files"].items():
        if (view not in VIEWS and view not in FACES) or filename != prefix + view + ".png" or filename not in files:
            raise ValueError(f"画像の指定を確認してください（{filename}）。")
        with Image.open(files[filename]) as img:
            images[view] = img.copy()
    if set(doc["records"]) != set(images):
        raise ValueError("採用画像と生成情報の組み合わせが一致しません。")
    return {"images": images, "records": doc["records"], "original_model": doc["original_model"],
            "candidate": None}, doc["edits"]
