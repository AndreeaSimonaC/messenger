"""Test identity-bound conversation key derivation."""

import unittest
from uuid import uuid4

from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
)
from cryptography.hazmat.primitives.asymmetric.x25519 import (
    X25519PrivateKey,
)

from client.encryption import derive_conversation_key
from client.key_store import ClientIdentity
from shared.key_validation import encode_public_key


class ConversationKeyTests(unittest.TestCase):
    """Verify conversation key agreement and isolation."""

    def setUp(self) -> None:
        """Generate three independent participant identities."""
        self.alice_id = str(uuid4())
        self.bob_id = str(uuid4())
        self.charlie_id = str(uuid4())

        self.alice = self._generate_identity()
        self.bob = self._generate_identity()
        self.charlie = self._generate_identity()

        self.alice_keys = {
            "user_id": self.alice_id,
            **self.alice.public_keys(),
        }

        self.bob_keys = {
            "user_id": self.bob_id,
            **self.bob.public_keys(),
        }

        self.charlie_keys = {
            "user_id": self.charlie_id,
            **self.charlie.public_keys(),
        }

    def _generate_identity(self) -> ClientIdentity:
        """Generate an independent cryptographic identity."""
        return ClientIdentity(
            X25519PrivateKey.generate(),
            Ed25519PrivateKey.generate(),
        )

    def _alice_key(self) -> bytes:
        """Derive Alice's conversation key with Bob."""
        return derive_conversation_key(
            self.alice_id,
            self.alice,
            self.bob_id,
            self.bob_keys,
        )

    def test_symmetric_key(self) -> None:
        """Verify that both participants derive identical keys."""
        bob_key = derive_conversation_key(
            self.bob_id,
            self.bob,
            self.alice_id,
            self.alice_keys,
        )

        self.assertEqual(self._alice_key(), bob_key)

    def test_key_length(self) -> None:
        """Verify the expected 256-bit key length."""
        self.assertEqual(len(self._alice_key()), 32)

    def test_deterministic_key(self) -> None:
        """Verify repeated derivation produces the same key."""
        self.assertEqual(
            self._alice_key(),
            self._alice_key(),
        )

    def test_conversation_isolation(self) -> None:
        """Derive different keys for different contacts."""
        charlie_key = derive_conversation_key(
            self.alice_id,
            self.alice,
            self.charlie_id,
            self.charlie_keys,
        )

        self.assertNotEqual(
            self._alice_key(),
            charlie_key,
        )

    def test_account_binding(self) -> None:
        """Verify that account identifiers affect derived keys."""
        other_id = str(uuid4())

        keys = {
            **self.bob_keys,
            "user_id": other_id,
        }

        other_key = derive_conversation_key(
            self.alice_id,
            self.alice,
            other_id,
            keys,
        )

        self.assertNotEqual(
            self._alice_key(),
            other_key,
        )

    def test_signing_key_binding(self) -> None:
        """Verify that signing keys affect the key context."""
        keys = {
            **self.bob_keys,
            "signing_key": self.charlie_keys["signing_key"],
        }

        changed_key = derive_conversation_key(
            self.alice_id,
            self.alice,
            self.bob_id,
            keys,
        )

        self.assertNotEqual(
            self._alice_key(),
            changed_key,
        )

    def test_identity_mismatch(self) -> None:
        """Reject public keys associated with another account."""
        with self.assertRaises(ValueError):
            derive_conversation_key(
                self.alice_id,
                self.alice,
                self.bob_id,
                self.charlie_keys,
            )

    def test_invalid_public_key(self) -> None:
        """Reject an invalid contact exchange key."""
        keys = {
            **self.bob_keys,
            "exchange_key": "invalid",
        }

        with self.assertRaises(ValueError):
            derive_conversation_key(
                self.alice_id,
                self.alice,
                self.bob_id,
                keys,
            )

    def test_self_conversation(self) -> None:
        """Reject key derivation with the same account."""
        with self.assertRaises(ValueError):
            derive_conversation_key(
                self.alice_id,
                self.alice,
                self.alice_id,
                self.alice_keys,
            )

    def test_low_order_public_key(self) -> None:
        """Reject a key producing an invalid shared secret."""
        keys = {
            **self.bob_keys,
            "exchange_key": encode_public_key(
                b"\x01" + bytes(31),
            ),
        }

        with self.assertRaises(ValueError):
            derive_conversation_key(
                self.alice_id,
                self.alice,
                self.bob_id,
                keys,
            )
