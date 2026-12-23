"""Provide client-side cryptographic utilities."""

import os
from hmac import compare_digest

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric.x25519 import (
    X25519PrivateKey,
    X25519PublicKey,
)
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from client.key_store import ClientIdentity
from shared.key_validation import (
    decode_public_key,
    validate_public_key,
)
from shared.message_validation import validate_identifier

KEY_LENGTH = 32
NONCE_LENGTH = 12
KEY_CONTEXT = b"Port2K-E2EE-v1"
CONVERSATION_CONTEXT = b"Port2K-Conversation-v1"

def generate_private_key() -> X25519PrivateKey:
    """Generate an X25519 private key."""
    return X25519PrivateKey.generate()


def derive_shared_key(
    private_key: X25519PrivateKey,
    public_key: X25519PublicKey,
    *,
    context: bytes = KEY_CONTEXT,
) -> bytes:
    """Derive a symmetric key from an X25519 shared secret."""
    shared_secret = private_key.exchange(public_key)

    if compare_digest(shared_secret, bytes(KEY_LENGTH)):
        raise ValueError("Invalid shared secret.")

    return HKDF(
        algorithm=hashes.SHA256(),
        length=KEY_LENGTH,
        salt=None,
        info=context,
    ).derive(shared_secret)

def derive_conversation_key(
    local_id: str,
    identity: ClientIdentity,
    contact_id: str,
    contact_keys: dict[str, str],
) -> bytes:
    """Derive a shared key bound to both account identities."""
    validate_identifier(local_id, "local user ID")
    validate_identifier(contact_id, "contact ID")

    if local_id == contact_id:
        raise ValueError("Invalid conversation participants.")

    if contact_keys.get("user_id") != contact_id:
        raise ValueError("Unexpected contact identity.")

    remote_exchange = decode_public_key(
        validate_public_key(contact_keys.get("exchange_key")),
    )

    remote_signing = decode_public_key(
        validate_public_key(contact_keys.get("signing_key")),
    )

    local_exchange = identity.exchange_key.public_key()
    local_signing = identity.signing_key.public_key()

    participants = sorted([
        (
            local_id,
            local_exchange.public_bytes_raw(),
            local_signing.public_bytes_raw(),
        ),
        (
            contact_id,
            remote_exchange,
            remote_signing,
        ),
    ])

    context = CONVERSATION_CONTEXT + b"".join(
        user_id.encode("ascii") + exchange_key + signing_key
        for user_id, exchange_key, signing_key in participants
    )

    public_key = X25519PublicKey.from_public_bytes(
        remote_exchange,
    )

    return derive_shared_key(
        identity.exchange_key,
        public_key,
        context=context,
    )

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
