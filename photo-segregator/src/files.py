"""File helpers: find images recursively, build safe names, read folder structure."""
import os
import re

IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


def find_images(root: str) -> list[str]:
    """Every image under root, including all subfolders. Hidden files and folders are skipped."""
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if not d.startswith(".")]
        for name in filenames:
            if name.startswith("."):
                continue
            if os.path.splitext(name)[1].lower() in IMAGE_EXT:
                found.append(os.path.join(dirpath, name))
    return sorted(found)


def photo_id_for(path: str) -> str:
    """Same format as photo_path in labels.csv, e.g. data/raw/Madurai/a1.jpg."""
    return os.path.relpath(path).replace(os.sep, "/")


def safe_folder(name: str) -> str:
    """One folder name made safe: no slashes, no '..', no control characters."""
    name = name.replace("..", "")
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", name).strip(" .")
    return name[:80] or "unnamed"


def source_parts(path: str, root: str = "data/raw") -> list[str]:
    """Folders between the root and the photo: 'Madurai/theppakulam/t1.jpg' -> ['Madurai', 'theppakulam']."""
    rel = os.path.relpath(os.path.dirname(path), root)
    if rel == ".":
        return []
    return [safe_folder(p) for p in rel.replace(os.sep, "/").split("/") if p]