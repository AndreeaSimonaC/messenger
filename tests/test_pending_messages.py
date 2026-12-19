"""Test persistent pending message storage and delivery confirmation."""

import unittest
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from server.client_registry import ClientRegistry
from server.contacts import ContactService
from server.database import Database
from server.messaging import route_message
from server.session_registry import SessionRegistry


class PendingMessageTests(unittest.TestCase):
    """Verify storage and ownership of undelivered messages."""

    def setUp(self) -> None:
        """Create an isolated database and accepted friendship."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)

        self.path = Path(directory.name) / "test.db"
        self.database = Database(self.path)

        self.alice = self.database.create_user(
            "alice", "Alice", "alice@example.com", "test_hash",
        )

        self.bob = self.database.create_user(
            "bob", "Bob", "bob@example.com", "test_hash",
        )

        self.charlie = self.database.create_user(
            "charlie", "Charlie", "charlie@example.com", "test_hash",
        )

        friendship_id = self.database.create_friend_request(
            self.alice, self.bob,
        )

        self.database.respond_to_friend_request(
            friendship_id, self.bob, True,
        )

    def _message(self, recipient_id: str) -> dict[str, str]:
        """Create a valid pending message.

        Args:
            recipient_id: Intended message recipient.

        Returns:
            Message record.
        """
        return {
            "message_id": str(uuid4()),
            "sender_id": self.alice,
            "recipient_id": recipient_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "content": "Hello, stranger!",
        }

    def test_persistence(self) -> None:
        """Verify that pending messages survive database reopening."""
        message = self._message(self.bob)

        self.assertTrue(
            self.database.queue_pending_message(message),
        )

        restored = Database(self.path)

        self.assertEqual(
            restored.get_pending_messages(self.bob), [message],
        )

    def test_recipient_isolation(self) -> None:
        """Ensure pending messages are visible only to recipients."""
        message = self._message(self.bob)
        self.database.queue_pending_message(message)

        self.assertEqual(
            self.database.get_pending_messages(self.alice), [],
        )

        self.assertEqual(
            self.database.get_pending_messages(self.charlie), [],
        )

        self.assertEqual(
            self.database.get_pending_messages(self.bob), [message],
        )

    def test_acknowledgment(self) -> None:
        """Verify removal after the recipient confirms delivery."""
        message = self._message(self.bob)
        self.database.queue_pending_message(message)

        self.assertFalse(
            self.database.acknowledge_message(
                self.alice, message["message_id"],
            ),
        )

        self.assertTrue(
            self.database.acknowledge_message(
                self.bob, message["message_id"],
            ),
        )

        self.assertEqual(
            self.database.get_pending_messages(self.bob), [],
        )

    def test_unrelated_recipient(self) -> None:
        """Reject pending messages outside accepted friendships."""
        message = self._message(self.charlie)

        self.assertFalse(
            self.database.queue_pending_message(message),
        )

    def test_blocked_contact(self) -> None:
        """Remove queued messages when a contact becomes blocked."""
        message = self._message(self.bob)
        self.database.queue_pending_message(message)

        self.database.block_user(self.bob, self.alice)

        self.assertEqual(
            self.database.get_pending_messages(self.bob), [],
        )

        self.assertFalse(
            self.database.queue_pending_message(message),
        )

    def test_removed_contact(self) -> None:
        """Remove queued messages after friendship removal."""
        message = self._message(self.bob)
        self.database.queue_pending_message(message)

        self.database.remove_friend(self.alice, self.bob)

        self.assertEqual(
            self.database.get_pending_messages(self.bob), [],
        )

    def test_offline_message_routing(self) -> None:
        """Verify that messages to offline contacts are accepted."""
        sessions = SessionRegistry()
        registry = ClientRegistry()
        contacts = ContactService(self.database, sessions)

        message = route_message(
            self.alice,
            self.bob,
            "See you later!",
            contacts,
            sessions,
            registry,
        )

        self.assertEqual(
            self.database.get_pending_messages(self.bob),
            [message],
        )

        self.assertEqual(message["content"], "See you later!")

if __name__ == "__main__":
    unittest.main()
