"""Encrypt and decrypt client-side text message records."""

from client.encryption import decrypt_message, encrypt_message
from shared.encrypted_message import (
    decode_encrypted_content,
    encode_encrypted_content,
    message_associated_data,
    validate_encrypted_message,
)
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
        "content": encode_encrypted_content(
            nonce, ciphertext,
        ),
    }


def decrypt_text_message(
    key: bytes,
    message: dict[str, str],
) -> dict[str, str]:
    """Decrypt, authenticate and validate a text message."""
    record = validate_encrypted_message(message)

    nonce, ciphertext = decode_encrypted_content(
        record["content"],
    )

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
