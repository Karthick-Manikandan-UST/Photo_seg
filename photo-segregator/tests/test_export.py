"""Tests the copy step on temporary folders, with approvals written to a temporary log."""
import csv
import glob
import os

import pytest

import src.approvals as approvals
from src.approvals import fingerprint, record_decision
from src.export_engine import check_plan, dest_dir_parts, run_export
from src.files import safe_folder, source_parts


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(approvals, "APPROVAL_LOG", str(tmp_path / "log.jsonl"))
    raw = tmp_path / "raw"
    (raw / "Madurai" / "theppakulam").mkdir(parents=True)
    t1 = raw / "Madurai" / "theppakulam" / "t1.jpg"
    t1.write_bytes(b"fake-image")
    return tmp_path, raw, t1


def test_source_parts_keep_nesting(env):
    _, raw, t1 = env
    assert source_parts(str(t1), str(raw)) == ["Madurai", "theppakulam"]


def test_top_level_photo_has_no_extra_folder(env):
    _, raw, _ = env
    top = raw / "a1.jpg"
    top.write_bytes(b"x")
    assert source_parts(str(top), str(raw)) == []


def test_safe_folder_removes_path_tricks():
    cleaned = safe_folder("../../etc/passwd")
    assert "/" not in cleaned and ".." not in cleaned


def test_check_plan_rejects_unsafe_folder():
    with pytest.raises(ValueError):
        check_plan([{"photo_id": "a", "folder": "../x"}])


def test_export_blocked_without_approval(env):
    tmp, raw, t1 = env
    plan = [{"photo_id": "data/raw/Madurai/theppakulam/t1.jpg", "folder": "Per1"}]
    source_map = {plan[0]["photo_id"]: str(t1)}
    with pytest.raises(PermissionError):
        run_export(plan, source_map, str(tmp / "out"), fingerprint("plan"), data_root=str(raw))


def test_rejected_decision_blocks_export(env):
    tmp, raw, t1 = env
    fp = fingerprint("plan")
    record_decision("run_on_real_data", fp, approved=False)
    plan = [{"photo_id": "data/raw/Madurai/theppakulam/t1.jpg", "folder": "Per1"}]
    with pytest.raises(PermissionError):
        run_export(plan, {plan[0]["photo_id"]: str(t1)}, str(tmp / "out"), fp, data_root=str(raw))


def test_changed_plan_is_not_covered_by_old_approval(env):
    tmp, raw, t1 = env
    record_decision("run_on_real_data", fingerprint("plan A"), approved=True)
    plan = [{"photo_id": "data/raw/Madurai/theppakulam/t1.jpg", "folder": "Per1"}]
    with pytest.raises(PermissionError):
        run_export(plan, {plan[0]["photo_id"]: str(t1)}, str(tmp / "out"),
                   fingerprint("plan B"), data_root=str(raw))


def test_copies_into_nested_person_folders(env):
    tmp, raw, t1 = env
    fp = fingerprint("plan")
    record_decision("run_on_real_data", fp, approved=True)
    plan = [{"photo_id": "data/raw/Madurai/theppakulam/t1.jpg", "folder": "Per1"}]
    out = tmp / "out"

    manifest = run_export(plan, {plan[0]["photo_id"]: str(t1)}, str(out), fp, data_root=str(raw))

    copied = glob.glob(str(out / "Madurai" / "theppakulam" / "Per1" / "t1__*.jpg"))
    assert len(copied) == 1
    with open(manifest, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert rows[0]["status"] == "copied"


def test_output_inside_source_is_refused(env):
    tmp, raw, t1 = env
    fp = fingerprint("plan")
    record_decision("run_on_real_data", fp, approved=True)
    plan = [{"photo_id": "data/raw/Madurai/theppakulam/t1.jpg", "folder": "Per1"}]
    with pytest.raises(ValueError):
        run_export(plan, {plan[0]["photo_id"]: str(t1)}, str(raw / "export"), fp, data_root=str(raw))