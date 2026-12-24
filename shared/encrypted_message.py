"""Validate encrypted message records and payloads."""

import json
from base64 import b64decode, b64encode
from binascii import Error

from shared.image_validation import MAX_IMAGE_BYTES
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
ENCRYPTED_IMAGE_PREFIX = "e2ee:image:v1:"

MAX_ENCRYPTED_IMAGE_BYTES = (
    MAX_IMAGE_BYTES + NONCE_LENGTH + TAG_LENGTH
)

MAX_ENCODED_IMAGE_LENGTH = (
    len(ENCRYPTED_IMAGE_PREFIX)
    + 4 * ((MAX_ENCRYPTED_IMAGE_BYTES + 2) // 3)
)

def encrypted_content_prefix(value: object) -> str:
    """Identify the supported encrypted payload type."""
    if not isinstance(value, str):
        raise ValueError("Invalid encrypted content.")

    if value.startswith(ENCRYPTED_PREFIX):
        return ENCRYPTED_PREFIX

    if value.startswith(ENCRYPTED_IMAGE_PREFIX):
        return ENCRYPTED_IMAGE_PREFIX

    raise ValueError("Invalid encrypted content.")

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


def message_associated_data(
    value: object,
    prefix: str = ENCRYPTED_PREFIX,
) -> bytes:
    """Serialize message metadata for authenticated encryption."""
    if prefix not in (ENCRYPTED_PREFIX, ENCRYPTED_IMAGE_PREFIX):
        raise ValueError("Unsupported encrypted content.")

    metadata = json.dumps(
        message_metadata(value),
        sort_keys=True,
        separators=(",", ":"),
    )

    return prefix.encode("ascii") + metadata.encode("utf-8")

def encode_encrypted_content(
    nonce: bytes, ciphertext: bytes,
    prefix: str = ENCRYPTED_PREFIX,
) -> str:
    """Encode an encrypted payload for JSON transmission."""
    if len(nonce) != NONCE_LENGTH:
        raise ValueError("Invalid nonce length.")

    if prefix not in (ENCRYPTED_PREFIX, ENCRYPTED_IMAGE_PREFIX):
        raise ValueError("Unsupported encrypted content.")

    value = prefix + b64encode(
        nonce + ciphertext,
    ).decode("ascii")

    decode_encrypted_content(value)

    return value

def decode_encrypted_content(
    value: object,
) -> tuple[bytes, bytes]:
    """Decode and validate an encrypted message payload."""
    if not isinstance(value, str):
        raise ValueError("Invalid encrypted content.")

    prefix = encrypted_content_prefix(value)

    if prefix == ENCRYPTED_IMAGE_PREFIX:
        max_encoded_length = MAX_ENCODED_IMAGE_LENGTH
        max_encrypted_bytes = MAX_ENCRYPTED_IMAGE_BYTES
    else:
        max_encoded_length = MAX_ENCODED_LENGTH
        max_encrypted_bytes = MAX_ENCRYPTED_BYTES

    if len(value) > max_encoded_length:
        raise ValueError("Invalid encrypted content.")

    encoded = value[len(prefix):]

    try:
        payload = b64decode(encoded, validate=True)
    except (Error, ValueError) as error:
        raise ValueError("Invalid encrypted encoding.") from error

    if not (
        NONCE_LENGTH + TAG_LENGTH
        < len(payload)
        <= max_encrypted_bytes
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
