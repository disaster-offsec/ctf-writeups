import json
import re
from dataclasses import dataclass

from clearing.catalog import lookup
from clearing.errors import ApiError


CASE_PATTERN = re.compile(r"^CASE-20[0-9]{2}-[0-9]{5}$")
RAW_BATCH_KEYS = re.compile(rb'"ref"[\x20\t\r\n]*:')


@dataclass(frozen=True)
class PreviewDecision:
    batch_ref: str
    case_ref: str
    layout: str


def require_object(value, field):
    if not isinstance(value, dict):
        raise ApiError(422, "invalid_envelope", f"{field} must be an object")
    return value


def require_string(value, field):
    if not isinstance(value, str) or not value:
        raise ApiError(422, "invalid_envelope", f"{field} must be a string")
    return value


def require_case_ref(value):
    case_ref = require_string(value, "case_ref")
    if not CASE_PATTERN.fullmatch(case_ref):
        raise ApiError(422, "case_ref_invalid", "Invalid case reference")
    return case_ref


def edge_precheck(raw):
    if len(RAW_BATCH_KEYS.findall(raw)) != 1:
        raise ApiError(
            409,
            "selection_ambiguous",
            "Exactly one batch selector is required",
        )


def preserve_first(pairs):
    result = {}
    for key, value in pairs:
        result.setdefault(key, value)
    return result


def policy_view(raw):
    return json.loads(raw, object_pairs_hook=preserve_first)


def processing_view(raw):
    return json.loads(raw)


def check_preview(envelope):
    envelope = require_object(envelope, "request")
    context = require_object(envelope.get("context"), "context")
    selection = require_object(envelope.get("selection"), "selection")
    batch = require_object(selection.get("batch"), "selection.batch")

    if context.get("channel") != "partner_portal":
        raise ApiError(403, "channel_forbidden", "Unsupported channel")

    if context.get("operation") != "preview":
        raise ApiError(403, "operation_forbidden", "Unsupported operation")

    if selection.get("layout") != "digest":
        raise ApiError(422, "layout_invalid", "Digest layout is required")

    case_ref = require_case_ref(envelope.get("case_ref"))
    batch_ref = require_string(batch.get("ref"), "selection.batch.ref")
    record = lookup(batch_ref)
    if record is None:
        raise ApiError(404, "batch_unknown", "Unknown batch reference")

    if record.channel != "partner" or record.state == "sealed":
        raise ApiError(403, "batch_restricted", "Preview is not permitted")

    return PreviewDecision(
        batch_ref=batch_ref,
        case_ref=case_ref,
        layout="digest",
    )


def select_processing_batch(envelope, case_ref):
    envelope = require_object(envelope, "request")
    if require_case_ref(envelope.get("case_ref")) != case_ref:
        raise ApiError(409, "case_context_changed", "Case context changed")

    selection = require_object(envelope.get("selection"), "selection")
    batch = require_object(selection.get("batch"), "selection.batch")
    batch_ref = require_string(batch.get("ref"), "selection.batch.ref")

    if lookup(batch_ref) is None:
        raise ApiError(404, "batch_unknown", "Unknown batch reference")

    return batch_ref
