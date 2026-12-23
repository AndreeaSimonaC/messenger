"""Validate encrypted message records and payloads."""

import json
from base64 import b64decode, b64encode
from binascii import Error

from shared.message_validation import (
    MAX_TEXT_LENGTH,
    MESSAGE_FIELDS,
    validate_identifier,
    validate_timestamp,
)

ENCRYPTED_PREFIX = "e2ee:v1:"
NONCE_LENGTH = 12
TAG_LENGTH = 16
MAX_ENCRYPTED_BYTES = (
    MAX_TEXT_LENGTH * 4 + NONCE_LENGTH + TAG_LENGTH
)
MAX_ENCODED_LENGTH = (
    len(ENCRYPTED_PREFIX)
    + 4 * ((MAX_ENCRYPTED_BYTES + 2) // 3)
)


def message_metadata(value: object) -> dict[str, str]:
    """Validate metadata shared by plaintext and encrypted records."""
    if not isinstance(value, dict):
        raise ValueError("Invalid message structure.")

    if set(value) != set(MESSAGE_FIELDS):
        raise ValueError("Invalid message fields.")

    metadata = {
        "message_id": validate_identifier(
            value["message_id"], "message ID",
        ),
        "sender_id": validate_identifier(
            value["sender_id"], "sender ID",
        ),
        "recipient_id": validate_identifier(
            value["recipient_id"], "recipient ID",
        ),
        "timestamp": validate_timestamp(value["timestamp"]),
    }

    if metadata["sender_id"] == metadata["recipient_id"]:
        raise ValueError("Invalid message participants.")

    return metadata


def message_associated_data(value: object) -> bytes:
    """Serialize message metadata for authenticated encryption."""
    metadata = json.dumps(
        message_metadata(value),
        sort_keys=True,
        separators=(",", ":"),
    )

    return ENCRYPTED_PREFIX.encode("ascii") + metadata.encode("utf-8")


def encode_encrypted_content(
    nonce: bytes, ciphertext: bytes,
) -> str:
    """Encode an encrypted payload for JSON transmission."""
    if len(nonce) != NONCE_LENGTH:
        raise ValueError("Invalid nonce length.")

    value = ENCRYPTED_PREFIX + b64encode(
        nonce + ciphertext,
    ).decode("ascii")

    decode_encrypted_content(value)

    return value


def decode_encrypted_content(value: object) -> tuple[bytes, bytes]:
    """Decode and validate an encrypted message payload."""
    if not isinstance(value, str):
        raise ValueError("Invalid encrypted content.")

    if (
        not value.startswith(ENCRYPTED_PREFIX)
        or len(value) > MAX_ENCODED_LENGTH
    ):
        raise ValueError("Invalid encrypted content.")

    encoded = value[len(ENCRYPTED_PREFIX):]

    try:
        payload = b64decode(encoded, validate=True)
    except (Error, ValueError) as error:
        raise ValueError("Invalid encrypted encoding.") from error

    if not (
        NONCE_LENGTH + TAG_LENGTH
        < len(payload)
        <= MAX_ENCRYPTED_BYTES
    ):
        raise ValueError("Invalid encrypted payload length.")

    if b64encode(payload).decode("ascii") != encoded:
        raise ValueError("Invalid encrypted encoding.")

    return (
        payload[:NONCE_LENGTH],
        payload[NONCE_LENGTH:],
    )


def validate_encrypted_message(value: object) -> dict[str, str]:
    """Validate an encrypted record without decrypting its content."""
    metadata = message_metadata(value)

    content = value["content"]
    decode_encrypted_content(content)

    return {
        **metadata,
        "content": content,
    }
