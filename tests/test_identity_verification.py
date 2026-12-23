"""Test cryptographic identity fingerprint verification."""

import unittest
from uuid import uuid4

from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
)
from cryptography.hazmat.primitives.asymmetric.x25519 import (
    X25519PrivateKey,
)

from client.identity_verification import (
    format_fingerprint,
    identity_fingerprint,
    normalize_fingerprint,
    verify_fingerprint,
)
from client.key_store import ClientIdentity


class IdentityVerificationTests(unittest.TestCase):
    """Verify identity fingerprint generation and comparison."""

    def setUp(self) -> None:
        """Generate independent identities for fingerprint tests."""
        self.alice_id = str(uuid4())
        self.bob_id = str(uuid4())

        self.alice = ClientIdentity(
            X25519PrivateKey.generate(),
            Ed25519PrivateKey.generate(),
        )

        self.bob = ClientIdentity(
            X25519PrivateKey.generate(),
            Ed25519PrivateKey.generate(),
        )

        self.alice_keys = self.alice.public_keys()
        self.bob_keys = self.bob.public_keys()

        self.fingerprint = identity_fingerprint(
            self.alice_id,
            self.alice_keys,
        )

    def test_fingerprint_length(self) -> None:
        """Verify the complete SHA-256 fingerprint length."""
        normalized = normalize_fingerprint(self.fingerprint)

        self.assertEqual(len(normalized), 64)

    def test_fingerprint_format(self) -> None:
        """Verify readable fingerprint formatting."""
        groups = self.fingerprint.split()

        self.assertEqual(len(groups), 8)
        self.assertTrue(
            all(len(group) == 8 for group in groups),
        )

    def test_deterministic_fingerprint(self) -> None:
        """Generate identical fingerprints for unchanged keys."""
        repeated = identity_fingerprint(
            self.alice_id,
            self.alice_keys,
        )

        self.assertEqual(self.fingerprint, repeated)

    def test_account_binding(self) -> None:
        """Generate different fingerprints for different IDs."""
        other = identity_fingerprint(
            self.bob_id,
            self.alice_keys,
        )

        self.assertNotEqual(self.fingerprint, other)

    def test_exchange_key_change(self) -> None:
        """Detect replacement of the X25519 public key."""
        keys = {
            **self.alice_keys,
            "exchange_key": self.bob_keys["exchange_key"],
        }

        self.assertFalse(
            verify_fingerprint(
                self.alice_id, keys, self.fingerprint,
            ),
        )

    def test_signing_key_change(self) -> None:
        """Detect replacement of the Ed25519 public key."""
        keys = {
            **self.alice_keys,
            "signing_key": self.bob_keys["signing_key"],
        }

        self.assertFalse(
            verify_fingerprint(
                self.alice_id, keys, self.fingerprint,
            ),
        )

    def test_successful_verification(self) -> None:
        """Accept a matching identity fingerprint."""
        self.assertTrue(
            verify_fingerprint(
                self.alice_id,
                self.alice_keys,
                self.fingerprint,
            ),
        )

    def test_normalization(self) -> None:
        """Accept equivalent fingerprint representations."""
        normalized = self.fingerprint.replace(" ", "-").lower()

        self.assertTrue(
            verify_fingerprint(
                self.alice_id,
                self.alice_keys,
                normalized,
            ),
        )

        self.assertEqual(
            format_fingerprint(normalized),
            self.fingerprint,
        )

    def test_invalid_fingerprint(self) -> None:
        """Reject malformed hexadecimal fingerprints."""
        for value in ("", "invalid", "Z" * 64, "A" * 63):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    normalize_fingerprint(value)

    def test_identity_mismatch(self) -> None:
        """Reject keys claiming an unexpected account ID."""
        keys = {
            **self.alice_keys,
            "user_id": self.bob_id,
        }

        with self.assertRaises(ValueError):
            identity_fingerprint(self.alice_id, keys)
