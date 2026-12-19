"""Test contact removal, blocking and unblocking."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from server.contacts import ContactError, ContactService
from server.database import BlockedContactError, Database
from server.session_registry import SessionRegistry


class ContactManagementTests(unittest.TestCase):
    """Verify persistent contact management operations."""

    def setUp(self) -> None:
        """Create an isolated database and test accounts."""
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)

        self.path = Path(self.directory.name) / "test.db"
        self.database = Database(self.path)
        self.sessions = SessionRegistry()
        self.contacts = ContactService(
            self.database, self.sessions,
        )

        self.alice = self.database.create_user(
            "alice", "Alice", "alice@example.com", "test_hash",
        )
        self.bob = self.database.create_user(
            "bob", "Bob", "bob@example.com", "test_hash",
        )

    def _create_friendship(self) -> None:
        """Create an accepted friendship between test accounts."""
        friendship_id = self.contacts.send_friend_request(
            self.alice, self.bob,
        )

        self.contacts.respond_to_request(
            self.bob, friendship_id, True,
        )

    def test_remove_contact(self) -> None:
        """Verify reciprocal removal of an accepted friendship."""
        self._create_friendship()

        self.contacts.remove_contact(self.alice, self.bob)

        self.assertEqual(self.contacts.get_friends(self.alice), [])
        self.assertEqual(self.contacts.get_friends(self.bob), [])

    def test_remove_nonexistent_contact(self) -> None:
        """Reject removal of a nonexistent friendship."""
        with self.assertRaises(ContactError):
            self.contacts.remove_contact(self.alice, self.bob)

    def test_add_again_after_removal(self) -> None:
        """Allow another friend request after contact removal."""
        self._create_friendship()
        self.contacts.remove_contact(self.alice, self.bob)

        friendship_id = self.contacts.send_friend_request(
            self.alice, self.bob,
        )

        self.assertIsNotNone(friendship_id)

    def test_block_contact(self) -> None:
        """Verify that blocking removes an accepted friendship."""
        self._create_friendship()

        self.contacts.block_contact(self.alice, self.bob)

        self.assertEqual(self.contacts.get_friends(self.alice), [])
        self.assertEqual(self.contacts.get_friends(self.bob), [])

        self.assertTrue(
            self.database.is_blocked_between(self.alice, self.bob),
        )

    def test_block_pending_request(self) -> None:
        """Verify removal of pending requests when blocking."""
        self.contacts.send_friend_request(self.bob, self.alice)

        self.contacts.block_contact(self.alice, self.bob)

        self.assertEqual(
            self.contacts.get_pending_requests(self.alice), [],
        )

    def test_block_prevents_requests(self) -> None:
        """Prevent friendship requests in both directions."""
        self.contacts.block_contact(self.alice, self.bob)

        with self.assertRaises(ContactError):
            self.contacts.send_friend_request(self.alice, self.bob)

        with self.assertRaises(ContactError):
            self.contacts.send_friend_request(self.bob, self.alice)

    def test_database_block_enforcement(self) -> None:
        """Prevent blocked friendships at the database layer."""
        self.contacts.block_contact(self.alice, self.bob)

        with self.assertRaises(BlockedContactError):
            self.database.create_friend_request(self.bob, self.alice)

    def test_block_prevents_search(self) -> None:
        """Prevent discovery between blocked accounts."""
        self.contacts.block_contact(self.alice, self.bob)

        with self.assertRaises(ContactError):
            self.contacts.search_user(self.alice, "bob")

        with self.assertRaises(ContactError):
            self.contacts.search_user(self.bob, "alice")

    def test_blocked_contact_list(self) -> None:
        """Verify that block lists belong to the blocking account."""
        self.contacts.block_contact(self.alice, self.bob)

        blocked = self.contacts.get_blocked_contacts(self.alice)

        self.assertEqual(len(blocked), 1)
        self.assertEqual(blocked[0]["user_id"], self.bob)
        self.assertEqual(
            set(blocked[0]),
            {"user_id", "username", "display_name"},
        )

        self.assertEqual(
            self.contacts.get_blocked_contacts(self.bob), [],
        )

    def test_duplicate_block(self) -> None:
        """Verify that repeated blocking creates no duplicate rows."""
        self.contacts.block_contact(self.alice, self.bob)
        self.contacts.block_contact(self.alice, self.bob)

        blocked = self.contacts.get_blocked_contacts(self.alice)

        self.assertEqual(len(blocked), 1)

    def test_unblock_contact(self) -> None:
        """Allow new requests without restoring old friendships."""
        self._create_friendship()
        self.contacts.block_contact(self.alice, self.bob)
        self.contacts.unblock_contact(self.alice, self.bob)

        self.assertFalse(
            self.database.is_blocked_between(self.alice, self.bob),
        )

        self.assertEqual(self.contacts.get_friends(self.alice), [])

        self.contacts.send_friend_request(self.bob, self.alice)

        self.assertEqual(
            len(self.contacts.get_pending_requests(self.alice)), 1,
        )

    def test_unauthorized_unblock(self) -> None:
        """Prevent blocked accounts from removing another block."""
        self.contacts.block_contact(self.alice, self.bob)

        with self.assertRaises(ContactError):
            self.contacts.unblock_contact(self.bob, self.alice)

        self.assertTrue(
            self.database.is_blocked_between(self.alice, self.bob),
        )

    def test_mutual_blocks(self) -> None:
        """Preserve the other account's independent block."""
        self.contacts.block_contact(self.alice, self.bob)
        self.contacts.block_contact(self.bob, self.alice)

        self.contacts.unblock_contact(self.alice, self.bob)

        self.assertTrue(
            self.database.is_blocked_between(self.alice, self.bob),
        )

    def test_self_block(self) -> None:
        """Reject attempts to block the current account."""
        with self.assertRaises(ContactError):
            self.contacts.block_contact(self.alice, self.alice)

    def test_unknown_contact(self) -> None:
        """Reject attempts to block an unknown account."""
        with self.assertRaises(ContactError):
            self.contacts.block_contact(self.alice, "unknown")

    def test_persistent_block(self) -> None:
        """Verify persistence after reopening the database."""
        self.contacts.block_contact(self.alice, self.bob)

        database = Database(self.path)

        self.assertTrue(
            database.is_blocked_between(self.alice, self.bob),
        )


if __name__ == "__main__":
    unittest.main()
