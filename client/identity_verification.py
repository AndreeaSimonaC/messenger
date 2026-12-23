"""Generate and verify cryptographic identity fingerprints."""

from hashlib import sha256
from hmac import compare_digest
from string import hexdigits

from shared.key_validation import (
    decode_public_key,
    validate_public_key,
)
from shared.message_validation import validate_identifier

FINGERPRINT_CONTEXT = b"Port2K-Identity-v1"
FINGERPRINT_LENGTH = 64
FINGERPRINT_GROUP_SIZE = 8


def normalize_fingerprint(value: str) -> str:
    """Validate and normalize a hexadecimal fingerprint."""
    if not isinstance(value, str):
        raise ValueError("Invalid identity fingerprint.")

    normalized = value.replace(" ", "").replace("-", "")

    if (
        len(normalized) != FINGERPRINT_LENGTH
        or any(char not in hexdigits for char in normalized)
    ):
        raise ValueError("Invalid identity fingerprint.")

    return normalized.upper()


def format_fingerprint(value: str) -> str:
    """Format a fingerprint into readable hexadecimal groups."""
    normalized = normalize_fingerprint(value)

    return " ".join(
        normalized[index:index + FINGERPRINT_GROUP_SIZE]
        for index in range(
            0, FINGERPRINT_LENGTH, FINGERPRINT_GROUP_SIZE,
        )
    )


def identity_fingerprint(
    user_id: str,
    public_keys: dict[str, str],
) -> str:
    """Generate a fingerprint bound to an account identity."""
    validate_identifier(user_id, "user ID")

    if public_keys.get("user_id", user_id) != user_id:
        raise ValueError("Unexpected public key identity.")

    exchange_key = decode_public_key(
        validate_public_key(public_keys.get("exchange_key")),
    )

    signing_key = decode_public_key(
        validate_public_key(public_keys.get("signing_key")),
    )

    payload = (
        FINGERPRINT_CONTEXT
        + user_id.encode("ascii")
        + exchange_key
        + signing_key
    )

    return format_fingerprint(
        sha256(payload).hexdigest(),
    )


def verify_fingerprint(
    user_id: str,
    public_keys: dict[str, str],
    expected: str,
) -> bool:
    """Compare an identity with an independently known fingerprint."""
    actual = identity_fingerprint(user_id, public_keys)

    return compare_digest(
        normalize_fingerprint(actual),
        normalize_fingerprint(expected),
    )
