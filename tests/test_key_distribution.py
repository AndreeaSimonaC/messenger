"""Test authenticated public key distribution."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
)
from cryptography.hazmat.primitives.asymmetric.x25519 import (
    X25519PrivateKey,
)

from client.key_store import ClientIdentity
from server.auth import AuthenticationError
from server.contacts import ContactError, ContactService
from server.database import Database
from server.main import _process_contact_request
from server.session_registry import SessionRegistry


class KeyDistributionTests(unittest.TestCase):
    """Verify public key registration and access restrictions."""

    def setUp(self) -> None:
        """Initialize accounts and cryptographic identities."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)

        self.database = Database(
            Path(directory.name) / "test.db",
        )

        self.contacts = ContactService(
            self.database, SessionRegistry(),
        )

        self.alice_id = self.database.create_user(
            "alice", "Alice", "alice@example.com", "hash",
        )

        self.bob_id = self.database.create_user(
            "bob", "Bob", "bob@example.com", "hash",
        )

        self.alice = {"user_id": self.alice_id}
        self.bob = {"user_id": self.bob_id}

        identity = ClientIdentity(
            X25519PrivateKey.generate(),
            Ed25519PrivateKey.generate(),
        )

        self.keys = identity.public_keys()

        self.registration = {
            "type": "register_public_keys",
            **self.keys,
        }

        self.retrieval = {
            "type": "get_public_keys",
            "contact_id": self.alice_id,
        }

    def _accept_friendship(self) -> None:
        """Create an accepted friendship between both accounts."""
        friendship_id = self.database.create_friend_request(
            self.alice_id, self.bob_id,
        )

        self.database.respond_to_friend_request(
            friendship_id, self.bob_id, True,
        )

    def _register_alice(self) -> None:
        """Register Alice's cryptographic identity."""
        _process_contact_request(
            self.registration, self.contacts, self.alice,
        )

    def test_registration(self) -> None:
        """Register keys for the authenticated account."""
        response = _process_contact_request(
            self.registration, self.contacts, self.alice,
        )

        self.assertEqual(
            response["type"], "register_public_keys_success",
        )

        stored = self.database.get_public_keys(self.alice_id)

        self.assertEqual(
            stored["exchange_key"], self.keys["exchange_key"],
        )

    def test_unauthenticated_registration(self) -> None:
        """Reject registration without an authenticated session."""
        with self.assertRaises(AuthenticationError):
            _process_contact_request(
                self.registration, self.contacts, {},
            )

    def test_identity_spoofing(self) -> None:
        """Reject registration for another account."""
        request = {
            **self.registration,
            "user_id": self.bob_id,
        }

        with self.assertRaises(ContactError):
            _process_contact_request(
                request, self.contacts, self.alice,
            )

        self.assertIsNone(
            self.database.get_public_keys(self.bob_id),
        )

    def test_invalid_key(self) -> None:
        """Reject invalid public key registration."""
        request = {
            **self.registration,
            "exchange_key": "invalid",
        }

        with self.assertRaises(ContactError):
            _process_contact_request(
                request, self.contacts, self.alice,
            )

    def test_friend_retrieval(self) -> None:
        """Allow public key retrieval by an accepted friend."""
        self._register_alice()
        self._accept_friendship()

        response = _process_contact_request(
            self.retrieval, self.contacts, self.bob,
        )

        self.assertEqual(
            response["type"], "public_keys_success",
        )

        self.assertEqual(
            response["keys"]["exchange_key"],
            self.keys["exchange_key"],
        )

    def test_non_friend_retrieval(self) -> None:
        """Reject key retrieval without an accepted friendship."""
        self._register_alice()

        with self.assertRaises(ContactError):
            _process_contact_request(
                self.retrieval, self.contacts, self.bob,
            )

    def test_blocked_contact(self) -> None:
        """Reject key retrieval after contact blocking."""
        self._register_alice()
        self._accept_friendship()

        self.database.block_user(
            self.alice_id, self.bob_id,
        )

        with self.assertRaises(ContactError):
            _process_contact_request(
                self.retrieval, self.contacts, self.bob,
            )

    def test_missing_keys(self) -> None:
        """Reject retrieval of an unregistered identity."""
        self._accept_friendship()

        with self.assertRaises(ContactError):
            _process_contact_request(
                self.retrieval, self.contacts, self.bob,
            )

    def test_unauthenticated_retrieval(self) -> None:
        """Reject key retrieval without authentication."""
        with self.assertRaises(AuthenticationError):
            _process_contact_request(
                self.retrieval, self.contacts, {},
            )
