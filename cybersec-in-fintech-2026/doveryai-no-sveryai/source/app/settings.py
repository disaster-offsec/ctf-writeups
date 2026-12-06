import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_ROOT = Path(
    os.getenv("CLEARING_DATA_ROOT", "/srv/clearing-data")
).resolve()
EXPORT_ROOT = DATA_ROOT / "public"
CONTEXT_FILE = DATA_ROOT / "private" / "settlement-window.json"
SIGNING_KEY_FILE = Path(
    os.getenv("SIGNING_KEY_FILE", "/srv/clearing-keys/dispatch.key")
)

PUBLIC_CASE = "RCL-2610-0042-REVIEW"
PUBLIC_RECEIPT = "OBS-2610-042"
SUBJECT = "analyst:shift-a"
WINDOW = "2026-10-16"
