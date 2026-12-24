"""Approved photo-copying boundary."""
"""The only file that copies real photos. It runs only after the run checkpoint and its approval check."""
import collections
import csv
import datetime
import hashlib
import os
import shutil

from src.approvals import is_approved
from src.files import safe_folder, source_parts

LABELS = "data/labels.csv"
DATA_ROOT = "data/raw"


def _taken_at(path: str) -> str:
    """Stand-in date from the file's modified time. Replace with EXIF date later."""
    if os.path.exists(path):
        return datetime.date.fromtimestamp(os.path.getmtime(path)).isoformat()
    return "1970-01-01"


class LabelDB:
    """Read-only database built from labels.csv. Gives the generated function a db object."""

    def __init__(self, labels_path: str = LABELS):
        photos: dict[str, set[str]] = {}
        with open(labels_path, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                photos.setdefault(row["photo_path"].strip(), set()).add(row["person_name"].strip())
        self._photos = [
            {"photo_id": p, "taken_at": _taken_at(p), "people": sorted(people)}
            for p, people in sorted(photos.items())
        ]

    def photos_for_people(self, names):
        wanted = set(names)
        return [dict(p, people=list(p["people"])) for p in self._photos if wanted & set(p["people"])]

    def all_names(self) -> list[str]:
        return sorted({n for p in self._photos for n in p["people"]})


def check_plan(plan) -> list[dict]:
    """Reject unsafe output from the generated function before anything is copied."""
    if not isinstance(plan, list):
        raise ValueError("export_selection must return a list")
    clean = []
    for item in plan:
        pid, folder = item.get("photo_id"), item.get("folder")
        if not isinstance(pid, str) or not isinstance(folder, str):
            raise ValueError(f"bad item: {item}")
        if folder.startswith(("/", "\\")) or ".." in folder or "\\" in folder:
            raise ValueError(f"unsafe folder value: {folder!r}")
        clean.append({"photo_id": pid, "folder": folder})
    return clean


def dest_dir_parts(src: str, folder: str, data_root: str = DATA_ROOT) -> list[str]:
    """Source folders first, then the person/group/year folder (scoped rule)."""
    person = [safe_folder(p) for p in folder.split("/") if p.strip()]
    return [*source_parts(src, data_root), *person]


def dest_filename(photo_id: str, src: str) -> str:
    """Original name plus a short hash of the photo ID, so names never clash."""
    base, ext = os.path.splitext(os.path.basename(src))
    tag = hashlib.sha1(photo_id.encode("utf-8")).hexdigest()[:8]
    return f"{safe_folder(base)}__{tag}{ext.lower()}"


def summarize(plan: list[dict], source_map: dict[str, str], out_root: str,
              data_root: str = DATA_ROOT, limit: int = 60) -> str:
    """Text shown at the run checkpoint: the exact destination paths."""
    lines = []
    missing = 0
    for item in plan:
        src = source_map.get(item["photo_id"])
        if src is None:
            missing += 1
            continue
        rel = "/".join([*dest_dir_parts(src, item["folder"], data_root), dest_filename(item["photo_id"], src)])
        lines.append(f"{out_root}/{rel}")
    lines.sort()
    header = f"Copy {len(lines)} files into {out_root}/ (missing sources: {missing})"
    shown = lines[:limit]
    more = f"\n... and {len(lines) - limit} more" if len(lines) > limit else ""
    return header + "\n" + "\n".join(shown) + more


def run_export(plan: list[dict], source_map: dict[str, str], out_root: str,
               run_fp: str, data_root: str = DATA_ROOT) -> str:
    """Copy the photos. Refuses unless this exact run was approved."""
    if not is_approved("run_on_real_data", run_fp):
        raise PermissionError("Blocked: no run approval for this exact plan and code")

    out_abs = os.path.abspath(out_root)
    data_abs = os.path.abspath(data_root)
    if (out_abs == data_abs or out_abs.startswith(data_abs + os.sep)
            or data_abs.startswith(out_abs + os.sep)):
        raise ValueError("The output folder must not overlap the source folder")

    os.makedirs(out_abs, exist_ok=True)
    rows = []
    for item in plan:
        pid = item["photo_id"]
        src = source_map.get(pid)
        if src is None or not os.path.exists(src):
            rows.append({"photo_id": pid, "folder": item["folder"], "dest": "", "status": "source_missing"})
            continue
        dest_dir = os.path.join(out_abs, *dest_dir_parts(src, item["folder"], data_root))
        os.makedirs(dest_dir, exist_ok=True)
        dest = os.path.join(dest_dir, dest_filename(pid, src))
        shutil.copy2(src, dest)
        rows.append({"photo_id": pid, "folder": item["folder"], "dest": dest, "status": "copied"})

    manifest = os.path.join(out_abs, "manifest.csv")
    with open(manifest, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["photo_id", "folder", "dest", "status"])
        writer.writeheader()
        writer.writerows(rows)
    return manifest