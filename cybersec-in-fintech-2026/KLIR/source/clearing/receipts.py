import base64
import binascii
import hashlib
import hmac
import json
import os
import secrets
import time

from clearing.errors import ApiError


ISSUER = "klyr-attestation-v3"
ACTOR = "partner-gateway-07"
PREVIEW_AUDIENCE = "workbench.preview"
ENDORSE_AUDIENCE = "controls.endorse"
RELEASE_AUDIENCE = "dispatch.release"
TOKEN_LIFETIME = 900


def signing_key():
    key = os.environ.get("RECEIPT_SIGNING_KEY", "")
    if len(key) < 24:
        raise RuntimeError("RECEIPT_SIGNING_KEY must be configured")
    return key.encode("utf-8")


def b64encode(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def b64decode(data):
    padding = "=" * (-len(data) % 4)
    return base64.b64decode(data + padding, altchars=b"-_", validate=True)


def encode_receipt(claims):
    payload = json.dumps(
        claims,
        separators=(",", ":"),
        sort_keys=True,
        ensure_ascii=False,
    ).encode("utf-8")
    encoded_payload = b64encode(payload)
    signature = hmac.new(
        signing_key(),
        encoded_payload.encode("ascii"),
        hashlib.sha256,
    ).digest()
    return f"{encoded_payload}.{b64encode(signature)}"


def mint_receipt(audience, batch, case_ref, extra=None):
    now = int(time.time())
    claims = {
        "iss": ISSUER,
        "aud": audience,
        "actor": ACTOR,
        "batch_ref": batch.reference,
        "window_ref": batch.window_ref,
        "case_ref": case_ref,
        "iat": now,
        "exp": now + TOKEN_LIFETIME,
        "jti": secrets.token_hex(12),
    }
    if extra is not None:
        claims.update(extra)
    return encode_receipt(claims), claims["exp"]


def open_receipt(receipt, audience):
    if not isinstance(receipt, str):
        raise ApiError(422, "receipt_missing", "A receipt is required")

    try:
        payload, supplied_signature = receipt.split(".")
        supplied = b64decode(supplied_signature)
        expected = hmac.new(
            signing_key(),
            payload.encode("ascii"),
            hashlib.sha256,
        ).digest()
        if not hmac.compare_digest(supplied, expected):
            raise ValueError("signature mismatch")
        claims = json.loads(b64decode(payload))
    except (ValueError, TypeError, UnicodeError, binascii.Error):
        raise ApiError(401, "receipt_invalid", "Receipt verification failed")

    if not isinstance(claims, dict):
        raise ApiError(401, "receipt_invalid", "Invalid receipt claims")

    if claims.get("iss") != ISSUER or claims.get("actor") != ACTOR:
        raise ApiError(401, "receipt_invalid", "Unrecognized receipt issuer")

    if claims.get("aud") != audience:
        raise ApiError(
            403, "receipt_audience_mismatch", "Wrong receipt purpose"
        )

    now = int(time.time())
    expires_at = claims.get("exp")
    issued_at = claims.get("iat")
    if (
        type(expires_at) is not int
        or type(issued_at) is not int
        or expires_at <= now
        or issued_at > now + 30
    ):
        raise ApiError(401, "receipt_expired", "Receipt is not current")

    return claims


def evidence_hash(preview_receipt, endorsement_receipt):
    if not isinstance(preview_receipt, str):
        raise ApiError(422, "receipt_missing", "Preview receipt is required")
    if not isinstance(endorsement_receipt, str):
        raise ApiError(
            422, "receipt_missing", "Endorsement receipt is required"
        )

    material = (
        b"klyr/evidence/v3\x00"
        + preview_receipt.encode("utf-8")
        + b"\x00"
        + endorsement_receipt.encode("utf-8")
    )
    return hashlib.sha256(material).hexdigest()
