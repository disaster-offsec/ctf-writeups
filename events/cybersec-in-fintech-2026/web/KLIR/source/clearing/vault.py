import os


CONTROL_REFERENCE = "CTL-2610-084"


def internal_handover(batch_ref, case_ref):
    marker = os.environ.get("CTF_FLAG", "")
    if not marker:
        raise RuntimeError("CTF_FLAG must be configured")

    return {
        "batch_ref": batch_ref,
        "case_ref": case_ref,
        "control_reference": CONTROL_REFERENCE,
        "route": "operations-corridor",
        "checkpoint": "closing-window",
        "review": {
            "state": "reconciled",
            "control_mark": marker,
        },
    }
