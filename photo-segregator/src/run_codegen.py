"""Driver entry point for the code-generation workflow."""
"""Driver. Runs the whole flow in order, with a checkpoint before each real-data step."""
import subprocess
import sys

from src.approvals import fingerprint, is_approved, request_approval
from src.chat_requirements import run_chat
from src.codegen import file_fingerprint, generate_code, load_generated, review_and_save
from src.export_engine import LabelDB, check_plan, run_export, summarize
from src.files import find_images, photo_id_for

OUT_ROOT = "export"


def main():
    # 1. Chat. Checkpoint 1 confirms the requirement inside run_chat().
    req = run_chat()
    if req is None:
        return

    # 2. Gemini writes the function. Automated checks + checkpoint 2 (save code).
    code = generate_code(req)
    path = review_and_save(code, "export_" + fingerprint(req)[:10])
    if path is None:
        return

    # 3. The saved file must have an approval for this exact text.
    code_fp = file_fingerprint(path)
    if not is_approved("save_generated_code", code_fp):
        print("BLOCKED: the saved code has no matching approval.")
        return

    # 4. Tests on fake data. Nothing touches real photos if they fail.
    if subprocess.run([sys.executable, "-m", "pytest", "tests/test_generated.py", "-q"]).returncode != 0:
        print("Tests failed. Nothing ran on real data.")
        return

    # 5. Build the plan from labels only (no photo copying yet).
    db = LabelDB()
    names = db.all_names() if req["scope"] == "all" else req["person_names"]
    fn = load_generated(path)
    plan = check_plan(fn(db, names, req["group_by"], req["date_start"],
                         req["date_end"], req["dedupe"]))

    # 6. Checkpoint 3: the approver sees the exact destination paths.
    source_map = {photo_id_for(p): p for p in find_images("data/raw")}
    run_fp = fingerprint({"code": code_fp, "requirement": req})
    if not request_approval("run_on_real_data", summarize(plan, source_map, OUT_ROOT), run_fp):
        print("BLOCKED: run not approved. Nothing was copied.")
        return

    # 7. Copy the photos and write the manifest.
    manifest = run_export(plan, source_map, OUT_ROOT, run_fp)
    print("Done. Manifest:", manifest)


if __name__ == "__main__":
    main()