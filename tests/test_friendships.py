"""Test persistent friendship requests and relationships."""

import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from server.database import Database


class FriendshipTests(unittest.TestCase):
    """Verify friendship operations and database constraints."""

    def setUp(self) -> None:
        """Create an isolated database with three sample accounts."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)

        self.path = Path(directory.name) / "test.db"
        self.database = Database(self.path)

        self.first = self.database.create_user(
            "andreea", "Andreea",
            "andreea@example.com", "test_hash",
        )
        self.second = self.database.create_user(
            "alex", "Alex",
            "alex@example.com", "test_hash",
        )
        self.third = self.database.create_user(
            "maria", "Maria",
            "maria@example.com", "test_hash",
        )

    def _create_request(self) -> str:
        """Create a sample pending friend request.

        Returns:
            Identifier of the new friendship request.
        """
        return self.database.create_friend_request(
            self.first, self.second,
        )

    def test_create_request(self) -> None:
        """Verify creation and retrieval of a pending request."""
        friendship_id = self._create_request()

        friendship = self.database.get_friendship(friendship_id)

        self.assertIsNotNone(friendship)
        self.assertEqual(friendship["sender_id"], self.first)
        self.assertEqual(friendship["receiver_id"], self.second)
        self.assertEqual(friendship["status"], "pending")

        reverse = self.database.get_friendship_between(
            self.second, self.first,
        )

        self.assertIsNotNone(reverse)
        self.assertEqual(reverse["friendship_id"], friendship_id)

    def test_duplicate_request(self) -> None:
        """Reject duplicate requests in the same direction."""
        self._create_request()

        with self.assertRaises(sqlite3.IntegrityError):
            self._create_request()

    def test_reverse_duplicate_request(self) -> None:
        """Reject duplicate requests in the opposite direction."""
        self._create_request()

        with self.assertRaises(sqlite3.IntegrityError):
            self.database.create_friend_request(
                self.second, self.first,
            )

    def test_self_request(self) -> None:
        """Prevent users from adding themselves."""
        with self.assertRaises(sqlite3.IntegrityError):
            self.database.create_friend_request(
                self.first, self.first,
            )

    def test_unknown_user(self) -> None:
        """Reject requests involving nonexistent accounts."""
        with self.assertRaises(sqlite3.IntegrityError):
            self.database.create_friend_request(
                self.first, "unknown-user",
            )

    def test_pending_requests(self) -> None:
        """Return pending requests only to the receiving account."""
        friendship_id = self._create_request()

        requests = self.database.get_pending_requests(self.second)

        self.assertEqual(len(requests), 1)
        self.assertEqual(requests[0]["friendship_id"], friendship_id)
        self.assertEqual(requests[0]["username"], "andreea")
        self.assertNotIn("password_hash", requests[0].keys())
        self.assertEqual(
            self.database.get_pending_requests(self.first), [],
        )

    def test_accept_request(self) -> None:
        """Create a mutual friendship after accepting a request."""
        friendship_id = self._create_request()

        self.assertTrue(
            self.database.respond_to_friend_request(
                friendship_id, self.second, True,
            ),
        )

        first_friends = self.database.get_friends(self.first)
        second_friends = self.database.get_friends(self.second)

        self.assertEqual(len(first_friends), 1)
        self.assertEqual(first_friends[0]["user_id"], self.second)

        self.assertEqual(len(second_friends), 1)
        self.assertEqual(second_friends[0]["user_id"], self.first)
        self.assertNotIn("password_hash", first_friends[0].keys())
        self.assertNotIn("email", first_friends[0].keys())

        self.assertEqual(
            self.database.get_pending_requests(self.second), [],
        )

    def test_decline_request(self) -> None:
        """Keep declined requests out of friends and pending lists."""
        friendship_id = self._create_request()

        self.assertTrue(
            self.database.respond_to_friend_request(
                friendship_id, self.second, False,
            ),
        )

        friendship = self.database.get_friendship(friendship_id)

        self.assertIsNotNone(friendship)
        self.assertEqual(friendship["status"], "declined")
        self.assertEqual(self.database.get_friends(self.first), [])
        self.assertEqual(
            self.database.get_pending_requests(self.second), [],
        )

    def test_unauthorized_response(self) -> None:
        """Prevent other accounts from responding to a request."""
        friendship_id = self._create_request()

        self.assertFalse(
            self.database.respond_to_friend_request(
                friendship_id, self.first, True,
            ),
        )

        self.assertFalse(
            self.database.respond_to_friend_request(
                friendship_id, self.third, True,
            ),
        )

        friendship = self.database.get_friendship(friendship_id)

        self.assertIsNotNone(friendship)
        self.assertEqual(friendship["status"], "pending")

    def test_remove_friend(self) -> None:
        """Remove an accepted friendship from both friend lists."""
        friendship_id = self._create_request()

        self.database.respond_to_friend_request(
            friendship_id, self.second, True,
        )

        self.assertTrue(
            self.database.remove_friend(self.second, self.first),
        )

        self.assertEqual(self.database.get_friends(self.first), [])
        self.assertEqual(self.database.get_friends(self.second), [])
        self.assertIsNone(self.database.get_friendship(friendship_id))

    def test_remove_pending_request(self) -> None:
        """Prevent removal of pending requests as accepted friends."""
        self._create_request()

        self.assertFalse(
            self.database.remove_friend(self.first, self.second),
        )

        self.assertEqual(
            len(self.database.get_pending_requests(self.second)), 1,
        )

    def test_persistence(self) -> None:
        """Preserve accepted friendships across database instances."""
        friendship_id = self._create_request()

        self.database.respond_to_friend_request(
            friendship_id, self.second, True,
        )

        database = Database(self.path)
        friends = database.get_friends(self.first)

        self.assertEqual(len(friends), 1)
        self.assertEqual(friends[0]["user_id"], self.second)


if __name__ == "__main__":
    unittest.main()
