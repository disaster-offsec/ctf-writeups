import hashlib

from clearing.catalog import listings, lookup
from clearing.errors import ApiError
from clearing.intake import (
    check_preview,
    edge_precheck,
    policy_view,
    processing_view,
    require_case_ref,
    require_object,
    require_string,
    select_processing_batch,
)
from clearing.receipts import (
    ACTOR,
    ENDORSE_AUDIENCE,
    PREVIEW_AUDIENCE,
    RELEASE_AUDIENCE,
    evidence_hash,
    mint_receipt,
    open_receipt,
)


EXPORT_FORMAT = "handover-json"
RELEASE_ROUTE = "settlement-handover"
ENDORSE_CHECKPOINT = "partner_registry"


def registry_response():
    return {
        "workspace": "KL-OPS-07",
        "actor": ACTOR,
        "entries": listings(),
        "preview_layouts": ["digest"],
        "release_route": RELEASE_ROUTE,
        "export_format": EXPORT_FORMAT,
    }


def preview(raw):
    edge_precheck(raw)
    checked = check_preview(policy_view(raw))
    batch_ref = select_processing_batch(
        processing_view(raw),
        checked.case_ref,
    )
    allowed_batch = lookup(checked.batch_ref)
    issued_batch = lookup(batch_ref)
    receipt, expires_at = mint_receipt(
        PREVIEW_AUDIENCE,
        issued_batch,
        checked.case_ref,
        {"layout": checked.layout},
    )

    return {
        "status": "prepared",
        "preview": {
            "batch_ref": allowed_batch.reference,
            "label": allowed_batch.label,
            "layout": checked.layout,
            "records": allowed_batch.records,
            "result": "eligible_for_preview",
        },
        "attestation": {
            "receipt": receipt,
            "expires_at": expires_at,
            "status": "preview_only",
        },
    }


def endorsement(body):
    body = require_object(body, "request")
    case_ref = require_case_ref(body.get("case_ref"))
    batch_ref = require_string(body.get("batch_ref"), "batch_ref")
    context = require_object(body.get("context"), "context")
    batch = lookup(batch_ref)
    if batch is None:
        raise ApiError(404, "batch_unknown", "Unknown batch reference")

    if batch.channel != "partner" or batch.state != "ready":
        raise ApiError(403, "endorsement_forbidden", "Control is unavailable")

    if (
        context.get("source") != ENDORSE_CHECKPOINT
        or context.get("profile") != batch.control_profile
    ):
        raise ApiError(
            422, "control_context_invalid", "Invalid control context"
        )

    receipt, expires_at = mint_receipt(
        ENDORSE_AUDIENCE,
        batch,
        case_ref,
        {"checkpoint": ENDORSE_CHECKPOINT},
    )
    return {
        "status": "endorsed",
        "control": {
            "batch_ref": batch.reference,
            "window_ref": batch.window_ref,
            "checkpoint": ENDORSE_CHECKPOINT,
        },
        "attestation": {"receipt": receipt, "expires_at": expires_at},
    }


def check_join(preview_claims, endorsement_claims, case_ref):
    if (
        preview_claims.get("case_ref") != case_ref
        or endorsement_claims.get("case_ref") != case_ref
    ):
        raise ApiError(403, "receipt_case_mismatch", "Case mismatch")

    if preview_claims.get("window_ref") != endorsement_claims.get(
        "window_ref"
    ):
        raise ApiError(403, "window_mismatch", "Control window mismatch")

    if preview_claims.get("layout") != "digest":
        raise ApiError(
            403, "receipt_layout_invalid", "Preview layout mismatch"
        )

    if endorsement_claims.get("checkpoint") != ENDORSE_CHECKPOINT:
        raise ApiError(403, "checkpoint_invalid", "Invalid checkpoint")

    batch = lookup(preview_claims.get("batch_ref"))
    if batch is None:
        raise ApiError(403, "receipt_subject_invalid", "Unknown subject")

    return batch


def release(body):
    body = require_object(body, "request")
    case_ref = require_case_ref(body.get("case_ref"))
    route = require_string(body.get("route"), "route")
    if route != RELEASE_ROUTE:
        raise ApiError(422, "release_route_invalid", "Unsupported route")

    proofs = require_object(body.get("proofs"), "proofs")
    preview_receipt = proofs.get("preview")
    endorsement_receipt = proofs.get("endorsement")
    preview_claims = open_receipt(preview_receipt, PREVIEW_AUDIENCE)
    endorsement_claims = open_receipt(
        endorsement_receipt,
        ENDORSE_AUDIENCE,
    )
    batch = check_join(preview_claims, endorsement_claims, case_ref)
    lineage = evidence_hash(preview_receipt, endorsement_receipt)
    receipt, expires_at = mint_receipt(
        RELEASE_AUDIENCE,
        batch,
        case_ref,
        {"route": RELEASE_ROUTE, "evidence": lineage},
    )
    return {
        "status": "authorized",
        "release": {
            "batch_ref": batch.reference,
            "window_ref": batch.window_ref,
            "route": RELEASE_ROUTE,
        },
        "attestation": {"receipt": receipt, "expires_at": expires_at},
    }


def export_document(body):
    body = require_object(body, "request")
    batch_ref = require_string(body.get("batch_ref"), "batch_ref")
    case_ref = require_case_ref(body.get("case_ref"))
    if body.get("format") != EXPORT_FORMAT:
        raise ApiError(422, "format_invalid", "Unsupported export format")

    claims = open_receipt(body.get("receipt"), RELEASE_AUDIENCE)
    if claims.get("batch_ref") != batch_ref:
        raise ApiError(403, "receipt_subject_mismatch", "Subject mismatch")
    if claims.get("case_ref") != case_ref:
        raise ApiError(403, "receipt_case_mismatch", "Case mismatch")
    if claims.get("route") != RELEASE_ROUTE:
        raise ApiError(403, "release_route_invalid", "Invalid release route")

    proofs = require_object(body.get("proofs"), "proofs")
    preview_receipt = proofs.get("preview")
    endorsement_receipt = proofs.get("endorsement")
    preview_claims = open_receipt(preview_receipt, PREVIEW_AUDIENCE)
    endorsement_claims = open_receipt(
        endorsement_receipt,
        ENDORSE_AUDIENCE,
    )
    batch = check_join(preview_claims, endorsement_claims, case_ref)
    if batch.reference != batch_ref:
        raise ApiError(403, "receipt_subject_mismatch", "Subject mismatch")

    provided_lineage = evidence_hash(preview_receipt, endorsement_receipt)
    if claims.get("evidence") != provided_lineage:
        raise ApiError(403, "evidence_mismatch", "Evidence chain mismatch")

    export_id = hashlib.sha256(
        f"{batch_ref}:{case_ref}:{provided_lineage}".encode("utf-8")
    ).hexdigest()[:16].upper()
    if batch.channel == "operations":
        from clearing.vault import internal_handover

        content = internal_handover(batch_ref, case_ref)
    else:
        content = {
            "batch_ref": batch_ref,
            "case_ref": case_ref,
            "summary": "Partner package confirmed for scheduled delivery",
            "delivery_status": "ready",
        }

    return {
        "status": "exported",
        "export_id": f"EXP-{export_id}",
        "artifact": {
            "name": f"{batch_ref}/{batch.artifact}",
            "content_type": "application/json",
            "document": content,
        },
    }
