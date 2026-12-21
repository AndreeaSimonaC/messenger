"""Provide client-side cryptographic utilities."""

import os

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric.x25519 import (
    X25519PrivateKey,
    X25519PublicKey,
)
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

KEY_LENGTH = 32
NONCE_LENGTH = 12
KEY_CONTEXT = b"Port2K-E2EE-v1"


def generate_private_key() -> X25519PrivateKey:
    """Generate an X25519 private key."""
    return X25519PrivateKey.generate()


def derive_shared_key(
    private_key: X25519PrivateKey,
    public_key: X25519PublicKey,
) -> bytes:
    """Derive a symmetric key from an X25519 shared secret."""
    shared_secret = private_key.exchange(public_key)

    return HKDF(
        algorithm=hashes.SHA256(),
        length=KEY_LENGTH,
        salt=None,
        info=KEY_CONTEXT,
    ).derive(shared_secret)


def encrypt_message(
    key: bytes,
    plaintext: bytes,
    associated_data: bytes = b"",
) -> tuple[bytes, bytes]:
    """Encrypt message content using AES-256-GCM."""
    if len(key) != KEY_LENGTH:
        raise ValueError("Invalid encryption key length.")

    nonce = os.urandom(NONCE_LENGTH)
    ciphertext = AESGCM(key).encrypt(
        nonce, plaintext, associated_data,
    )

    return nonce, ciphertext


def decrypt_message(
    key: bytes,
    nonce: bytes,
    ciphertext: bytes,
    associated_data: bytes = b"",
) -> bytes:
    """Decrypt and authenticate encrypted message content."""
    if len(key) != KEY_LENGTH:
        raise ValueError("Invalid encryption key length.")

    if len(nonce) != NONCE_LENGTH:
        raise ValueError("Invalid nonce length.")

    return AESGCM(key).decrypt(
        nonce, ciphertext, associated_data,
    )
