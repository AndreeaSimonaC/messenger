"""Test client-side cryptographic utilities."""

import unittest

from cryptography.exceptions import InvalidTag

from client.encryption import (
    decrypt_message,
    derive_shared_key,
    encrypt_message,
    generate_private_key,
)


class EncryptionTests(unittest.TestCase):
    """Test key agreement and authenticated encryption."""

    def setUp(self) -> None:
        """Generate independent participant keys."""
        self.alice = generate_private_key()
        self.bob = generate_private_key()

        self.alice_key = derive_shared_key(
            self.alice, self.bob.public_key(),
        )
        self.bob_key = derive_shared_key(
            self.bob, self.alice.public_key(),
        )

    def test_shared_key(self) -> None:
        """Verify that both participants derive the same key."""
        self.assertEqual(self.alice_key, self.bob_key)
        self.assertEqual(len(self.alice_key), 32)

    def test_encryption(self) -> None:
        """Verify encrypted message transmission."""
        plaintext = "Welcome back, stranger! 😊".encode("utf-8")

        nonce, ciphertext = encrypt_message(
            self.alice_key, plaintext,
        )

        self.assertNotEqual(ciphertext, plaintext)

        result = decrypt_message(
            self.bob_key, nonce, ciphertext,
        )

        self.assertEqual(result, plaintext)

    def test_unique_nonce(self) -> None:
        """Verify that repeated encryption uses different nonces."""
        first = encrypt_message(self.alice_key, b"Hello")
        second = encrypt_message(self.alice_key, b"Hello")

        self.assertNotEqual(first[0], second[0])
        self.assertNotEqual(first[1], second[1])

    def test_wrong_key(self) -> None:
        """Reject decryption using an unrelated key."""
        stranger = generate_private_key()
        wrong_key = derive_shared_key(
            stranger, self.bob.public_key(),
        )

        nonce, ciphertext = encrypt_message(
            self.alice_key, b"Private message",
        )

        with self.assertRaises(InvalidTag):
            decrypt_message(wrong_key, nonce, ciphertext)

    def test_modified_ciphertext(self) -> None:
        """Reject modified encrypted message content."""
        nonce, ciphertext = encrypt_message(
            self.alice_key, b"Hello",
        )

        modified = bytes([ciphertext[0] ^ 1]) + ciphertext[1:]

        with self.assertRaises(InvalidTag):
            decrypt_message(self.bob_key, nonce, modified)

    def test_associated_data(self) -> None:
        """Authenticate additional message metadata."""
        nonce, ciphertext = encrypt_message(
            self.alice_key, b"Hello", b"metadata",
        )

        result = decrypt_message(
            self.bob_key, nonce, ciphertext, b"metadata",
        )

        self.assertEqual(result, b"Hello")

        with self.assertRaises(InvalidTag):
            decrypt_message(
                self.bob_key, nonce, ciphertext, b"modified",
            )

    def test_invalid_key_length(self) -> None:
        """Reject invalid encryption key lengths."""
        with self.assertRaises(ValueError):
            encrypt_message(b"invalid", b"Hello")

    def test_invalid_nonce_length(self) -> None:
        """Reject invalid nonce lengths."""
        with self.assertRaises(ValueError):
            decrypt_message(self.bob_key, b"invalid", b"data")
