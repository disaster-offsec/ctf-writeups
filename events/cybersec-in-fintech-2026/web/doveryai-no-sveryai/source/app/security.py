import hashlib
import hmac
import json

from .persistence import signing_key
from .settings import PUBLIC_CASE, SUBJECT


def encode_record(record: dict[str, str]) -> bytes:
    payload = json.dumps(
        record,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return payload.encode("utf-8")


def sign_record(record: dict[str, str]) -> str:
    return hmac.new(
        signing_key(),
        encode_record(record),
        hashlib.sha256,
    ).hexdigest()


def verify_record(record: dict[str, str], signature: str) -> bool:
    if not isinstance(signature, str) or len(signature) != 64:
        return False
    return hmac.compare_digest(sign_record(record), signature)


def parse_auth_record(payload: bytes):
    def merge_pairs(pairs):
        return dict(reversed(pairs))

    return json.loads(payload, object_pairs_hook=merge_pairs)


def eligible(subject: str, case_ref: str, scope: str) -> bool:
    access = {
        SUBJECT: {
            "cases": [PUBLIC_CASE],
            "scopes": ["inspect"],
        },
        "controller:settlement": {
            "cases": ["*"],
            "scopes": ["inspect", "seal"],
        },
    }
    rule = access.get(subject)
    if rule is None:
        return False

    return scope in rule["scopes"] and (
        case_ref in rule["cases"] or "*" in rule["cases"]
    )
