"""Test encrypted text message records."""

import os
import unittest
from datetime import datetime, timezone
from uuid import uuid4

from cryptography.exceptions import InvalidTag

from client.message_crypto import (
    decrypt_text_message,
    encrypt_text_message,
)
from shared.encrypted_message import (
    decode_encrypted_content,
    encode_encrypted_content,
    validate_encrypted_message,
)
from shared.message_validation import MAX_TEXT_LENGTH


class MessageCryptoTests(unittest.TestCase):
    """Verify text encryption and message authentication."""

    def setUp(self) -> None:
        """Create a valid message and encryption key."""
        self.key = os.urandom(32)

        self.message = {
            "message_id": str(uuid4()),
            "sender_id": str(uuid4()),
            "recipient_id": str(uuid4()),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "content": "Welcome back, stranger! 😊",
        }

    def test_round_trip(self) -> None:
        """Recover the original encrypted message."""
        encrypted = encrypt_text_message(
            self.key, self.message,
        )

        decrypted = decrypt_text_message(
            self.key, encrypted,
        )

        self.assertEqual(decrypted, self.message)

    def test_encrypted_content(self) -> None:
        """Ensure plaintext is not transmitted as message content."""
        encrypted = encrypt_text_message(
            self.key, self.message,
        )

        self.assertNotEqual(
            encrypted["content"],
            self.message["content"],
        )

        self.assertEqual(
            validate_encrypted_message(encrypted),
            encrypted,
        )

    def test_wrong_key(self) -> None:
        """Reject decryption with an unrelated key."""
        encrypted = encrypt_text_message(
            self.key, self.message,
        )

        with self.assertRaises(InvalidTag):
            decrypt_text_message(
                os.urandom(32), encrypted,
            )

    def test_modified_metadata(self) -> None:
        """Reject tampering with authenticated message metadata."""
        encrypted = encrypt_text_message(
            self.key, self.message,
        )

        encrypted["sender_id"] = str(uuid4())

        with self.assertRaises(InvalidTag):
            decrypt_text_message(self.key, encrypted)

    def test_modified_ciphertext(self) -> None:
        """Reject tampering with encrypted message content."""
        encrypted = encrypt_text_message(
            self.key, self.message,
        )

        nonce, ciphertext = decode_encrypted_content(
            encrypted["content"],
        )

        modified = bytes([ciphertext[0] ^ 1]) + ciphertext[1:]

        encrypted["content"] = encode_encrypted_content(
            nonce, modified,
        )

        with self.assertRaises(InvalidTag):
            decrypt_text_message(self.key, encrypted)

    def test_plaintext_rejected(self) -> None:
        """Reject plaintext records as encrypted messages."""
        with self.assertRaises(ValueError):
            validate_encrypted_message(self.message)

    def test_maximum_unicode_length(self) -> None:
        """Support maximum-length messages containing emojis."""
        self.message["content"] = "😊" * MAX_TEXT_LENGTH

        encrypted = encrypt_text_message(
            self.key, self.message,
        )

        self.assertEqual(
            decrypt_text_message(self.key, encrypted),
            self.message,
        )

    def test_invalid_encoding(self) -> None:
        """Reject malformed encrypted message encoding."""
        with self.assertRaises(ValueError):
            decode_encrypted_content("e2ee:v1:!!!")
