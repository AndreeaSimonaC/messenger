"""Encrypt and decrypt client-side text and image messages."""

from client.encryption import decrypt_message, encrypt_message
from shared.encrypted_message import (
    ENCRYPTED_IMAGE_PREFIX,
    ENCRYPTED_PREFIX,
    decode_encrypted_content,
    encode_encrypted_content,
    encrypted_content_prefix,
    message_associated_data,
    message_metadata,
    validate_encrypted_message,
)
from shared.image_validation import validate_image
from shared.message_validation import validate_message


def encrypt_text_message(
    key: bytes,
    message: dict[str, str],
) -> dict[str, str]:
    """Encrypt validated text while preserving message metadata."""
    record = validate_message(message)

    nonce, ciphertext = encrypt_message(
        key,
        record["content"].encode("utf-8"),
        message_associated_data(record),
    )

    return {
        **record,
        "content": encode_encrypted_content(nonce, ciphertext),
    }


def decrypt_text_message(
    key: bytes,
    message: dict[str, str],
) -> dict[str, str]:
    """Decrypt, authenticate and validate a text message."""
    record = validate_encrypted_message(message)

    if encrypted_content_prefix(record["content"]) != ENCRYPTED_PREFIX:
        raise ValueError("Expected an encrypted text message.")

    nonce, ciphertext = decode_encrypted_content(record["content"])

    plaintext = decrypt_message(
        key,
        nonce,
        ciphertext,
        message_associated_data(record),
    )

    return validate_message({
        **record,
        "content": plaintext.decode("utf-8"),
    })


def encrypt_image_message(
    key: bytes,
    message: dict[str, object],
) -> dict[str, str]:
    """Encrypt a validated image while preserving message metadata."""
    metadata = message_metadata(message)
    content = message["content"]

    if not isinstance(content, bytes):
        raise ValueError("Invalid image content.")

    validate_image(content)

    nonce, ciphertext = encrypt_message(
        key,
        content,
        message_associated_data(message, ENCRYPTED_IMAGE_PREFIX),
    )

    return {
        **metadata,
        "content": encode_encrypted_content(
            nonce, ciphertext, ENCRYPTED_IMAGE_PREFIX,
        ),
    }


def decrypt_image_message(
    key: bytes,
    message: dict[str, str],
) -> dict[str, object]:
    """Decrypt, authenticate and validate an image message."""
    record = validate_encrypted_message(message)

    if (
        encrypted_content_prefix(record["content"])
        != ENCRYPTED_IMAGE_PREFIX
    ):
        raise ValueError("Expected an encrypted image message.")

    nonce, ciphertext = decode_encrypted_content(record["content"])

    content = decrypt_message(
        key,
        nonce,
        ciphertext,
        message_associated_data(record, ENCRYPTED_IMAGE_PREFIX),
    )

    validate_image(content)

    return {
        **record,
        "content": content,
    }
