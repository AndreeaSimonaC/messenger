"""Test user discovery and contact management operations."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from server.contacts import ContactError, ContactService
from server.database import Database
from server.main import _process_contact_request


class ContactTests(unittest.TestCase):
    """Verify user searches and friendship request validation."""

    def setUp(self) -> None:
        """Create a temporary database with two user accounts."""
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)

        self.database = Database(
            Path(self.directory.name) / "test.db",
        )

        self.contacts = ContactService(self.database)

        self.sender_id = self.database.create_user(
            "andreea", "Andreea",
            "andreea@example.com", "test_hash",
        )

        self.receiver_id = self.database.create_user(
            "alex2000", "Alex",
            "alex@example.com", "test_hash",
        )

    def test_search_user(self) -> None:
        """Verify that an existing user can be found."""
        user = self.contacts.search_user(
            self.sender_id, "alex2000",
        )

        self.assertEqual(user["user_id"], self.receiver_id)
        self.assertEqual(user["username"], "alex2000")
        self.assertEqual(user["display_name"], "Alex")
        self.assertEqual(user["relationship"], "none")

    def test_case_insensitive_search(self) -> None:
        """Verify that username searches ignore letter case."""
        user = self.contacts.search_user(
            self.sender_id, "ALEX2000",
        )

        self.assertEqual(user["user_id"], self.receiver_id)

    def test_unknown_user(self) -> None:
        """Verify that an unknown account is rejected."""
        with self.assertRaises(ContactError):
            self.contacts.search_user(self.sender_id, "unknown")

    def test_invalid_username(self) -> None:
        """Verify rejection of a malformed username."""
        with self.assertRaises(ContactError):
            self.contacts.search_user(self.sender_id, "!!!")

    def test_search_self(self) -> None:
        """Verify that users cannot select their own accounts."""
        with self.assertRaises(ContactError):
            self.contacts.search_user(self.sender_id, "andreea")

    def test_public_profile(self) -> None:
        """Verify that private account fields are not returned."""
        user = self.contacts.search_user(
            self.sender_id, "alex2000",
        )

        self.assertNotIn("email", user)
        self.assertNotIn("password_hash", user)
        self.assertNotIn("created_at", user)

    def test_send_friend_request(self) -> None:
        """Verify that a friendship request is stored as pending."""
        friendship_id = self.contacts.send_friend_request(
            self.sender_id, self.receiver_id,
        )

        friendship = self.database.get_friendship(friendship_id)

        self.assertIsNotNone(friendship)
        self.assertEqual(friendship["sender_id"], self.sender_id)
        self.assertEqual(friendship["receiver_id"], self.receiver_id)
        self.assertEqual(friendship["status"], "pending")

    def test_duplicate_request(self) -> None:
        """Verify rejection of duplicate friendship requests."""
        self.contacts.send_friend_request(
            self.sender_id, self.receiver_id,
        )

        with self.assertRaises(ContactError):
            self.contacts.send_friend_request(
                self.sender_id, self.receiver_id,
            )

    def test_reverse_request(self) -> None:
        """Verify rejection of requests in the opposite direction."""
        self.contacts.send_friend_request(
            self.sender_id, self.receiver_id,
        )

        with self.assertRaises(ContactError):
            self.contacts.send_friend_request(
                self.receiver_id, self.sender_id,
            )

    def test_request_self(self) -> None:
        """Verify that users cannot send requests to themselves."""
        with self.assertRaises(ContactError):
            self.contacts.send_friend_request(
                self.sender_id, self.sender_id,
            )

    def test_unknown_recipient(self) -> None:
        """Verify rejection of an unknown recipient identifier."""
        with self.assertRaises(ContactError):
            self.contacts.send_friend_request(
                self.sender_id, str(uuid4()),
            )

    def test_pending_relationship(self) -> None:
        """Verify that searches report an existing pending request."""
        self.contacts.send_friend_request(
            self.sender_id, self.receiver_id,
        )

        user = self.contacts.search_user(
            self.sender_id, "alex2000",
        )

        self.assertEqual(user["relationship"], "pending")

    def test_sender_from_session(self) -> None:
        """Verify that the server uses the authenticated sender ID."""
        response = _process_contact_request(
            {
                "type": "add_contact",
                "sender_id": self.receiver_id,
                "receiver_id": self.receiver_id,
            },
            self.contacts,
            {"user_id": self.sender_id},
        )

        friendship = self.database.get_friendship_between(
            self.sender_id, self.receiver_id,
        )

        self.assertEqual(response["type"], "add_contact_success")
        self.assertIsNotNone(friendship)
        self.assertEqual(friendship["sender_id"], self.sender_id)


if __name__ == "__main__":
    unittest.main()
