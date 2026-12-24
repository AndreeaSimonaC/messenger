"""Test encrypted text message records."""

import os
import unittest
from datetime import datetime, timezone
from uuid import uuid4

from cryptography.exceptions import InvalidTag

from client.message_crypto import (
    decrypt_image_message,
    decrypt_text_message,
    encrypt_image_message,
    encrypt_text_message,
)
from shared.encrypted_message import (
    ENCRYPTED_IMAGE_PREFIX,
    ENCRYPTED_PREFIX,
    decode_encrypted_content,
    encode_encrypted_content,
    validate_encrypted_message,
)
from shared.message_validation import MAX_TEXT_LENGTH
from tests.test_image_validation import create_image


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

class ImageMessageCryptoTests(unittest.TestCase):
    """Verify image encryption and message authentication."""

    def setUp(self) -> None:
        """Create a valid image message and encryption key."""
        self.key = os.urandom(32)

        self.message = {
            "message_id": str(uuid4()),
            "sender_id": str(uuid4()),
            "recipient_id": str(uuid4()),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "content": create_image("PNG"),
        }

    def test_png_round_trip(self) -> None:
        """Recover the original encrypted PNG image."""
        encrypted = encrypt_image_message(self.key, self.message)

        self.assertEqual(
            decrypt_image_message(self.key, encrypted),
            self.message,
        )

    def test_jpeg_round_trip(self) -> None:
        """Recover the original encrypted JPEG image."""
        self.message["content"] = create_image("JPEG")

        encrypted = encrypt_image_message(self.key, self.message)

        self.assertEqual(
            decrypt_image_message(self.key, encrypted),
            self.message,
        )

    def test_encrypted_content(self) -> None:
        """Verify the encrypted image payload format."""
        encrypted = encrypt_image_message(self.key, self.message)

        self.assertTrue(
            encrypted["content"].startswith(ENCRYPTED_IMAGE_PREFIX),
        )
        self.assertEqual(
            validate_encrypted_message(encrypted),
            encrypted,
        )

    def test_wrong_key(self) -> None:
        """Reject image decryption with an unrelated key."""
        encrypted = encrypt_image_message(self.key, self.message)

        with self.assertRaises(InvalidTag):
            decrypt_image_message(os.urandom(32), encrypted)

    def test_modified_metadata(self) -> None:
        """Reject modified image message metadata."""
        encrypted = encrypt_image_message(self.key, self.message)
        encrypted["sender_id"] = str(uuid4())

        with self.assertRaises(InvalidTag):
            decrypt_image_message(self.key, encrypted)

    def test_modified_ciphertext(self) -> None:
        """Reject modified encrypted image content."""
        encrypted = encrypt_image_message(self.key, self.message)

        nonce, ciphertext = decode_encrypted_content(
            encrypted["content"],
        )

        modified = bytes([ciphertext[0] ^ 1]) + ciphertext[1:]

        encrypted["content"] = encode_encrypted_content(
            nonce, modified, ENCRYPTED_IMAGE_PREFIX,
        )

        with self.assertRaises(InvalidTag):
            decrypt_image_message(self.key, encrypted)

    def test_modified_message_type(self) -> None:
        """Reject attempts to disguise an image as text."""
        encrypted = encrypt_image_message(self.key, self.message)

        encrypted["content"] = (
            ENCRYPTED_PREFIX
            + encrypted["content"][len(ENCRYPTED_IMAGE_PREFIX):]
        )

        with self.assertRaises(InvalidTag):
            decrypt_text_message(self.key, encrypted)

    def test_invalid_image(self) -> None:
        """Reject invalid image content before encryption."""
        self.message["content"] = b"Not an image"

        with self.assertRaises(ValueError):
            encrypt_image_message(self.key, self.message)

    def test_image_as_text(self) -> None:
        """Reject image messages passed to text decryption."""
        encrypted = encrypt_image_message(self.key, self.message)

        with self.assertRaises(ValueError):
            decrypt_text_message(self.key, encrypted)

    def test_text_as_image(self) -> None:
        """Reject text messages passed to image decryption."""
        message = {
            **self.message,
            "content": "Hello!",
        }

        encrypted = encrypt_text_message(self.key, message)

        with self.assertRaises(ValueError):
            decrypt_image_message(self.key, encrypted)
