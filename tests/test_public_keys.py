"""Test public key validation and persistent registration."""

import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
)
from cryptography.hazmat.primitives.asymmetric.x25519 import (
    X25519PrivateKey,
)

from client.key_store import ClientIdentity
from server.database import Database
from shared.key_validation import (
    decode_public_key,
    encode_public_key,
    validate_public_key,
)


class PublicKeyTests(unittest.TestCase):
    """Verify public key registration and validation."""

    def setUp(self) -> None:
        """Create an isolated database and account identity."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)

        self.path = Path(directory.name) / "test.db"
        self.database = Database(self.path)

        self.user_id = self.database.create_user(
            "alice",
            "Alice",
            "alice@example.com",
            "test_hash",
        )

        self.identity = ClientIdentity(
            X25519PrivateKey.generate(),
            Ed25519PrivateKey.generate(),
        )

        self.keys = self.identity.public_keys()

    def test_key_encoding(self) -> None:
        """Verify public key encoding and decoding."""
        raw = self.identity.exchange_key.public_key()
        raw = raw.public_bytes_raw()

        encoded = encode_public_key(raw)

        self.assertEqual(decode_public_key(encoded), raw)

    def test_invalid_key(self) -> None:
        """Reject invalid public key values."""
        for value in (None, "", 123, "invalid", "!" * 44):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    validate_public_key(value)

    def test_invalid_key_length(self) -> None:
        """Reject public keys with incorrect lengths."""
        with self.assertRaises(ValueError):
            encode_public_key(b"short")

    def test_zero_key(self) -> None:
        """Reject an all-zero public key."""
        with self.assertRaises(ValueError):
            encode_public_key(bytes(32))

    def test_register_keys(self) -> None:
        """Verify successful public key registration."""
        result = self.database.register_public_keys(
            self.user_id, **self.keys,
        )

        self.assertTrue(result)

        stored = self.database.get_public_keys(self.user_id)

        self.assertEqual(
            stored["exchange_key"], self.keys["exchange_key"],
        )
        self.assertEqual(
            stored["signing_key"], self.keys["signing_key"],
        )

    def test_repeated_registration(self) -> None:
        """Allow registration of an unchanged identity."""
        self.database.register_public_keys(
            self.user_id, **self.keys,
        )

        self.assertTrue(
            self.database.register_public_keys(
                self.user_id, **self.keys,
            ),
        )

    def test_prevent_replacement(self) -> None:
        """Prevent replacement of registered public keys."""
        self.database.register_public_keys(
            self.user_id, **self.keys,
        )

        other = ClientIdentity(
            X25519PrivateKey.generate(),
            Ed25519PrivateKey.generate(),
        )

        result = self.database.register_public_keys(
            self.user_id, **other.public_keys(),
        )

        self.assertFalse(result)

        stored = self.database.get_public_keys(self.user_id)

        self.assertEqual(
            stored["exchange_key"], self.keys["exchange_key"],
        )
        self.assertEqual(
            stored["signing_key"], self.keys["signing_key"],
        )

    def test_missing_keys(self) -> None:
        """Return None for an unregistered identity."""
        self.assertIsNone(
            self.database.get_public_keys(self.user_id),
        )

    def test_unknown_account(self) -> None:
        """Reject key registration for an unknown account."""
        with self.assertRaises(sqlite3.IntegrityError):
            self.database.register_public_keys(
                str(uuid4()), **self.keys,
            )

    def test_persistence(self) -> None:
        """Preserve registered keys across database instances."""
        self.database.register_public_keys(
            self.user_id, **self.keys,
        )

        database = Database(self.path)
        stored = database.get_public_keys(self.user_id)

        self.assertEqual(
            stored["exchange_key"], self.keys["exchange_key"],
        )
