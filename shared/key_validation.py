"""Validate public cryptographic keys."""

from base64 import b64decode, b64encode
from binascii import Error

PUBLIC_KEY_LENGTH = 32


def validate_public_key(value: object) -> str:
    """Validate a Base64-encoded public key."""
    if not isinstance(value, str) or len(value) != 44:
        raise ValueError("Invalid public key.")

    try:
        decoded = b64decode(value, validate=True)
    except (Error, ValueError) as error:
        raise ValueError("Invalid public key encoding.") from error

    if len(decoded) != PUBLIC_KEY_LENGTH:
        raise ValueError("Invalid public key length.")

    if decoded == bytes(PUBLIC_KEY_LENGTH):
        raise ValueError("Invalid public key value.")

    if b64encode(decoded).decode("ascii") != value:
        raise ValueError("Invalid public key encoding.")

    return value


def encode_public_key(value: bytes) -> str:
    """Encode a raw public key for JSON transmission."""
    encoded = b64encode(value).decode("ascii")
    return validate_public_key(encoded)


def decode_public_key(value: str) -> bytes:
    """Decode a validated public key."""
    return b64decode(validate_public_key(value))
