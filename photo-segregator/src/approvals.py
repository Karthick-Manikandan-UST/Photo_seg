"""Approval checkpoints and approval-log workflow."""
"""Human checkpoints. Every decision is logged. Approvals are tied to a content hash."""
import datetime
import getpass
import hashlib
import json
import os

APPROVAL_LOG = "approvals.jsonl"


def fingerprint(content) -> str:
    """SHA-256 of the exact content being approved (text, or a JSON-able object)."""
    if isinstance(content, str):
        data = content
    else:
        data = json.dumps(content, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def record_decision(action: str, fp: str, approved: bool) -> bool:
    """Append one decision to the audit log. Rejections are logged too."""
    record = {
        "time": datetime.datetime.now().isoformat(timespec="seconds"),
        "action": action,
        "fingerprint": fp,
        "reviewer": getpass.getuser(),
        "approved": approved,
    }
    with open(APPROVAL_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")
    return approved


def request_approval(action: str, summary: str, fp: str) -> bool:
    """Show a summary and wait for the reviewer to type APPROVE."""
    print(f"\n=== CHECKPOINT: {action} ===")
    print(summary)
    print(f"Fingerprint: {fp[:16]}...")
    answer = input("Type APPROVE to allow, anything else to reject: ").strip()
    return record_decision(action, fp, answer == "APPROVE")


def is_approved(action: str, fp: str) -> bool:
    """True only if the most recent decision for this action and exact content is approval."""
    if not os.path.exists(APPROVAL_LOG):
        return False
    latest = False
    with open(APPROVAL_LOG, encoding="utf-8-sig") as f:  # utf-8-sig skips a BOM if present
        for number, line in enumerate(f, start=1):
            if not line.strip():
                continue
            try:
                r = json.loads(line)
            except json.JSONDecodeError as e:
                raise ValueError(
                    f"approvals.jsonl line {number} is not valid JSON. "
                    "Open the file, fix or delete that line, then run again."
                ) from e
            if r["action"] == action and r["fingerprint"] == fp:
                latest = r["approved"]
    return latest