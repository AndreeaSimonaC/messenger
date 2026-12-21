"""Test persistent client cryptographic identities."""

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

from client.key_store import KeyStore


class KeyStoreTests(unittest.TestCase):
    """Test cryptographic identity storage and protection."""

    def setUp(self) -> None:
        """Create an isolated temporary key store."""
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)
        self.user_id = str(uuid4())
        self.password = b"test-password-123"

        self.store = KeyStore(self.user_id, self.root)

    def test_generate_identity(self) -> None:
        """Verify generation of both private keys."""
        identity = self.store.generate(self.password)

        self.assertIsInstance(
            identity.exchange_key, X25519PrivateKey,
        )
        self.assertIsInstance(
            identity.signing_key, Ed25519PrivateKey,
        )
        self.assertTrue(self.store.exists())

    def test_persistent_identity(self) -> None:
        """Verify that saved keys survive reinitialization."""
        first = self.store.generate(self.password)

        store = KeyStore(self.user_id, self.root)
        second = store.load(self.password)

        self.assertEqual(
            first.exchange_key.public_key().public_bytes_raw(),
            second.exchange_key.public_key().public_bytes_raw(),
        )

        self.assertEqual(
            first.signing_key.public_key().public_bytes_raw(),
            second.signing_key.public_key().public_bytes_raw(),
        )

    def test_encrypted_storage(self) -> None:
        """Verify that private keys are encrypted on disk."""
        self.store.generate(self.password)

        for path in (
            self.store.exchange_path,
            self.store.signing_path,
        ):
            self.assertIn(
                b"BEGIN ENCRYPTED PRIVATE KEY",
                path.read_bytes(),
            )

    def test_wrong_password(self) -> None:
        """Reject an incorrect private key password."""
        self.store.generate(self.password)

        with self.assertRaises(ValueError):
            self.store.load(b"wrong-password")

    def test_empty_password(self) -> None:
        """Reject an empty private key password."""
        with self.assertRaises(ValueError):
            self.store.generate(b"")

    def test_account_isolation(self) -> None:
        """Verify that accounts have independent identities."""
        first = self.store.generate(self.password)

        other = KeyStore(str(uuid4()), self.root)
        second = other.generate(self.password)

        self.assertNotEqual(
            first.exchange_key.public_key().public_bytes_raw(),
            second.exchange_key.public_key().public_bytes_raw(),
        )

        self.assertNotEqual(
            first.signing_key.public_key().public_bytes_raw(),
            second.signing_key.public_key().public_bytes_raw(),
        )

    def test_prevent_overwrite(self) -> None:
        """Prevent replacement of existing identity keys."""
        self.store.generate(self.password)

        with self.assertRaises(FileExistsError):
            self.store.generate(self.password)

    def test_missing_identity(self) -> None:
        """Reject loading an identity that does not exist."""
        with self.assertRaises(FileNotFoundError):
            self.store.load(self.password)

    def test_load_or_create(self) -> None:
        """Reuse an existing identity instead of replacing it."""
        first = self.store.load_or_create(self.password)
        second = self.store.load_or_create(self.password)

        self.assertEqual(
            first.exchange_key.public_key().public_bytes_raw(),
            second.exchange_key.public_key().public_bytes_raw(),
        )

    def test_incomplete_identity(self) -> None:
        """Prevent regeneration of an incomplete identity."""
        self.store.generate(self.password)
        self.store.signing_path.unlink()

        with self.assertRaises(FileExistsError):
            self.store.load_or_create(self.password)
