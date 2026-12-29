import json
import re
from pathlib import Path
from urllib.parse import unquote

from fastapi import APIRouter, Request
from starlette.responses import FileResponse, JSONResponse

from ..persistence import read_context
from ..security import eligible, parse_auth_record, sign_record, verify_record
from ..settings import (
    DATA_ROOT,
    EXPORT_ROOT,
    PUBLIC_CASE,
    PUBLIC_RECEIPT,
    SUBJECT,
    WINDOW,
)

api = APIRouter(prefix="/api/v1")
EXPORT_PATTERN = re.compile(r"reports/[A-Za-z0-9%_./-]+\.json\Z")
RECEIPT_PATTERN = re.compile(r"[A-Z0-9-]{8,48}\Z")


def bad(message: str, status: int = 400) -> JSONResponse:
    return JSONResponse({"error": message}, status_code=status)


def authenticated(request: Request) -> bool:
    return request.session.get("subject") == SUBJECT


@api.post("/auth/guest")
async def auth_guest(request: Request):
    request.session.clear()
    request.session["subject"] = SUBJECT
    return {
        "subject": SUBJECT,
        "role": "shift_analyst",
        "display_name": "Дежурный аналитик",
    }


@api.get("/me")
async def me(request: Request):
    if not authenticated(request):
        return bad("unauthenticated", 401)

    return {
        "subject": SUBJECT,
        "role": "shift_analyst",
        "display_name": "Дежурный аналитик",
    }


@api.get("/reconciliations")
async def reconciliations(request: Request):
    if not authenticated(request):
        return bad("unauthenticated", 401)

    return {
        "window": WINDOW,
        "cases": [
            {
                "case_ref": PUBLIC_CASE,
                "receipt_ref": PUBLIC_RECEIPT,
                "counterparty": "Северный процессинг",
                "net_position": "18 604 800.00 PLN",
                "state": "На сверке",
                "channel": "PLN / clearing B",
            }
        ],
    }


@api.get("/exports")
async def exports(request: Request):
    if not authenticated(request):
        return bad("unauthenticated", 401)

    return {
        "items": [
            {
                "path": "reports/daily-summary.json",
                "name": "Сводка смены",
                "format": "JSON",
            },
            {
                "path": "reports/draft-findings.json",
                "name": "Замечания аудитора",
                "format": "JSON",
            },
        ]
    }


@api.get("/exports/download")
async def exports_download(request: Request):
    if not authenticated(request):
        return bad("unauthenticated", 401)

    path = request.query_params.get("path", "")
    if len(path) > 512 or not EXPORT_PATTERN.fullmatch(path):
        return bad("invalid_export_path")
    if any(part in (".", "..") for part in Path(path).parts):
        return bad("invalid_export_path")

    resource = (EXPORT_ROOT / unquote(path)).resolve()
    if not resource.is_relative_to(DATA_ROOT):
        return bad("export_scope_violation", 403)
    if not resource.is_file():
        return bad("export_not_found", 404)

    return FileResponse(
        resource,
        media_type="application/json",
        filename=resource.name,
    )


@api.post("/attestations/draft")
async def draft_attestation(request: Request):
    if not authenticated(request):
        return bad("unauthenticated", 401)

    try:
        body = await request.json()
    except (json.JSONDecodeError, UnicodeDecodeError):
        return bad("invalid_json")

    if not isinstance(body, dict):
        return bad("invalid_json")

    case_ref = body.get("case_ref")
    receipt_ref = body.get("receipt_ref")
    if not isinstance(case_ref, str) or not isinstance(receipt_ref, str):
        return bad("invalid_fields")
    if not RECEIPT_PATTERN.fullmatch(receipt_ref):
        return bad("invalid_receipt_ref")
    if not eligible(SUBJECT, case_ref, "inspect"):
        return bad("case_access_denied", 403)

    record = {
        "window": WINDOW,
        "subject": SUBJECT,
        "case_ref": case_ref,
        "receipt_ref": receipt_ref,
        "scope": "inspect",
    }
    return {
        "attestation": record,
        "signature": sign_record(record),
        "signing_profile": "dispatch-v3",
    }


@api.post("/attestations/dispatch")
async def dispatch_attestation(request: Request):
    if not authenticated(request):
        return bad("unauthenticated", 401)

    data = await request.body()
    if len(data) > 65536:
        return bad("payload_too_large", 413)

    try:
        verified_body = parse_auth_record(data)
        verified = verified_body["attestation"]
        signature = verified_body["signature"]

        if not isinstance(verified, dict):
            return bad("invalid_attestation")
        if not verify_record(verified, signature):
            return bad("signature_invalid", 403)
        if (
            verified.get("subject") != request.session["subject"]
            or verified.get("window") != WINDOW
        ):
            return bad("attestation_context_mismatch", 403)
        if not eligible(
            request.session["subject"],
            verified.get("case_ref"),
            verified.get("scope"),
        ):
            return bad("attestation_forbidden", 403)

        dispatch = json.loads(data)
        effective = dispatch["attestation"]
        if not isinstance(effective, dict):
            return bad("invalid_attestation")
    except (TypeError, ValueError, KeyError, AttributeError):
        return bad("invalid_dispatch_record")

    if effective.get("scope") == "inspect":
        return {
            "result": "accepted",
            "case_ref": effective.get("case_ref"),
            "receipt_ref": effective.get("receipt_ref"),
            "dispatch_state": "inspected_only",
        }
    if effective.get("scope") != "seal":
        return bad("unsupported_scope", 422)

    context = read_context()
    if effective.get("case_ref") != context["protected_case_ref"]:
        return bad("settlement_case_mismatch", 403)
    if effective.get("receipt_ref") != context["authorization_receipt"]:
        return bad("authorization_receipt_mismatch", 403)

    return {
        "result": "settlement_sealed",
        "case_ref": context["protected_case_ref"],
        "control_marker": request.app.state.flag,
        "window": context["window"],
    }
