import json
import secrets

from .settings import (
    CONTEXT_FILE,
    DATA_ROOT,
    EXPORT_ROOT,
    PUBLIC_CASE,
    PUBLIC_RECEIPT,
    SIGNING_KEY_FILE,
    WINDOW,
)


def initialize() -> None:
    (DATA_ROOT / "private").mkdir(parents=True, exist_ok=True)
    (EXPORT_ROOT / "reports").mkdir(parents=True, exist_ok=True)
    SIGNING_KEY_FILE.parent.mkdir(parents=True, exist_ok=True)

    if not SIGNING_KEY_FILE.exists():
        SIGNING_KEY_FILE.write_bytes(secrets.token_bytes(32))
        SIGNING_KEY_FILE.chmod(0o600)

    if not CONTEXT_FILE.exists():
        context = {
            "window": WINDOW,
            "protected_case_ref": (
                "RCL-2610-0042-" + secrets.token_hex(6).upper()
            ),
            "authorization_receipt": "ARC-" + secrets.token_hex(12).upper(),
            "reason": "unposted net position in external settlement window",
            "status": "pending_controller_attestation",
        }
        payload = json.dumps(context, ensure_ascii=False, indent=2)
        CONTEXT_FILE.write_text(payload + "\n", encoding="utf-8")
        CONTEXT_FILE.chmod(0o600)

    reports = {
        "daily-summary.json": {
            "export_kind": "shift_summary",
            "window": WINDOW,
            "case_ref": PUBLIC_CASE,
            "netting_status": "awaiting attestations",
            "visible_entries": 184,
            "suppressed_entries": 1,
        },
        "draft-findings.json": {
            "export_kind": "review_findings",
            "window": WINDOW,
            "case_ref": PUBLIC_CASE,
            "receipt_ref": PUBLIC_RECEIPT,
            "reviewer": "shift-a",
            "disposition": "inspection_only",
        },
    }

    for filename, report in reports.items():
        destination = EXPORT_ROOT / "reports" / filename
        if not destination.exists():
            payload = json.dumps(report, ensure_ascii=False, indent=2)
            destination.write_text(payload + "\n", encoding="utf-8")


def read_context() -> dict[str, str]:
    return json.loads(CONTEXT_FILE.read_text(encoding="utf-8"))


def signing_key() -> bytes:
    return SIGNING_KEY_FILE.read_bytes()
