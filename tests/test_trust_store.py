"""Test persistent contact identity trust management."""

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

from client.identity_verification import identity_fingerprint
from client.key_store import ClientIdentity
from client.trust_store import (
    ContactTrustStore,
    IdentityChangedError,
    TrustStatus,
)


class TrustStoreTests(unittest.TestCase):
    """Verify contact identity persistence and change detection."""

    def setUp(self) -> None:
        """Initialize an isolated account trust database."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)

        self.root = Path(directory.name)
        self.alice_id = str(uuid4())
        self.bob_id = str(uuid4())

        self.store = ContactTrustStore(
            self.alice_id, self.root,
        )

        self.original = ClientIdentity(
            X25519PrivateKey.generate(),
            Ed25519PrivateKey.generate(),
        )

        self.replacement = ClientIdentity(
            X25519PrivateKey.generate(),
            Ed25519PrivateKey.generate(),
        )

        self.keys = self.original.public_keys()
        self.changed_keys = self.replacement.public_keys()

        self.fingerprint = identity_fingerprint(
            self.bob_id, self.keys,
        )

    def test_first_observation(self) -> None:
        """Store new contact identities as unverified."""
        self.assertEqual(
            self.store.observe(self.bob_id, self.keys),
            TrustStatus.UNVERIFIED,
        )

    def test_repeated_observation(self) -> None:
        """Preserve trust for an unchanged identity."""
        self.store.observe(self.bob_id, self.keys)

        self.assertEqual(
            self.store.observe(self.bob_id, self.keys),
            TrustStatus.UNVERIFIED,
        )

    def test_manual_verification(self) -> None:
        """Mark a matching contact fingerprint as verified."""
        self.assertTrue(
            self.store.verify(
                self.bob_id, self.keys, self.fingerprint,
            ),
        )

        self.assertEqual(
            self.store.observe(self.bob_id, self.keys),
            TrustStatus.VERIFIED,
        )

    def test_wrong_fingerprint(self) -> None:
        """Reject verification with an incorrect fingerprint."""
        self.store.observe(self.bob_id, self.keys)

        self.assertFalse(
            self.store.verify(
                self.bob_id, self.keys, "0" * 64,
            ),
        )

        self.assertEqual(
            self.store.observe(self.bob_id, self.keys),
            TrustStatus.UNVERIFIED,
        )

    def test_identity_change(self) -> None:
        """Detect replacement of a previously verified identity."""
        self.store.verify(
            self.bob_id, self.keys, self.fingerprint,
        )

        self.assertEqual(
            self.store.observe(
                self.bob_id, self.changed_keys,
            ),
            TrustStatus.CHANGED,
        )

    def test_changed_identity_blocked(self) -> None:
        """Reject key usage after an unexpected identity change."""
        self.store.observe(self.bob_id, self.keys)

        with self.assertRaises(IdentityChangedError):
            self.store.require_usable(
                self.bob_id, self.changed_keys,
            )

    def test_change_persistence(self) -> None:
        """Require reverification even if original keys return."""
        self.store.observe(self.bob_id, self.keys)
        self.store.observe(self.bob_id, self.changed_keys)

        restarted = ContactTrustStore(
            self.alice_id, self.root,
        )

        with self.assertRaises(IdentityChangedError):
            restarted.require_usable(self.bob_id, self.keys)

    def test_reverification(self) -> None:
        """Accept changed keys only after manual verification."""
        self.store.observe(self.bob_id, self.keys)
        self.store.observe(self.bob_id, self.changed_keys)

        fingerprint = identity_fingerprint(
            self.bob_id, self.changed_keys,
        )

        self.assertTrue(
            self.store.verify(
                self.bob_id,
                self.changed_keys,
                fingerprint,
            ),
        )

        self.assertEqual(
            self.store.require_usable(
                self.bob_id, self.changed_keys,
            ),
            TrustStatus.VERIFIED,
        )

    def test_persistent_verification(self) -> None:
        """Preserve verified identities across application restarts."""
        self.store.verify(
            self.bob_id, self.keys, self.fingerprint,
        )

        restarted = ContactTrustStore(
            self.alice_id, self.root,
        )

        self.assertEqual(
            restarted.observe(self.bob_id, self.keys),
            TrustStatus.VERIFIED,
        )

    def test_account_isolation(self) -> None:
        """Maintain independent trust decisions between accounts."""
        self.store.verify(
            self.bob_id, self.keys, self.fingerprint,
        )

        another = ContactTrustStore(
            str(uuid4()), self.root,
        )

        self.assertEqual(
            another.observe(self.bob_id, self.keys),
            TrustStatus.UNVERIFIED,
        )

    def test_self_contact(self) -> None:
        """Reject trust records for the current account."""
        with self.assertRaises(ValueError):
            self.store.observe(self.alice_id, self.keys)
