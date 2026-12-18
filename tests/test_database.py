"""Test persistent account storage and database constraints."""

import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from server.database import Database


class DatabaseTests(unittest.TestCase):
    """Verify account creation, retrieval and persistence."""

    def setUp(self) -> None:
        """Create an isolated database for each test."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)

        self.path = Path(directory.name) / "test.db"
        self.database = Database(self.path)

    def _create_user(self) -> str:
        """Create a sample account for database tests.

        Returns:
            Permanent identifier of the sample account.
        """
        return self.database.create_user(
            "andreea",
            "Andreea",
            "andreea@example.com",
            "test_hash",
        )

    def test_create_user(self) -> None:
        """Verify account creation and assigned identifiers."""
        user_id = self._create_user()

        user = self.database.get_user_by_id(user_id)

        self.assertIsNotNone(user)
        self.assertEqual(user["username"], "andreea")
        self.assertEqual(user["display_name"], "Andreea")
        self.assertEqual(user["password_hash"], "test_hash")

    def test_find_by_username(self) -> None:
        """Verify case-insensitive username lookup."""
        user_id = self._create_user()

        user = self.database.get_user_by_username("ANDREEA")

        self.assertIsNotNone(user)
        self.assertEqual(user["user_id"], user_id)

    def test_find_by_email(self) -> None:
        """Verify account lookup by email address."""
        user_id = self._create_user()

        user = self.database.get_user_by_email("andreea@example.com")

        self.assertIsNotNone(user)
        self.assertEqual(user["user_id"], user_id)

    def test_duplicate_username(self) -> None:
        """Reject accounts with duplicate usernames."""
        self._create_user()

        with self.assertRaises(sqlite3.IntegrityError):
            self.database.create_user(
                "ANDREEA", "Another User",
                "another@example.com", "test_hash",
            )

    def test_duplicate_email(self) -> None:
        """Reject accounts with duplicate email addresses."""
        self._create_user()

        with self.assertRaises(sqlite3.IntegrityError):
            self.database.create_user(
                "another", "Another User",
                "andreea@example.com", "test_hash",
            )

    def test_missing_user(self) -> None:
        """Return None when the requested account does not exist."""
        self.assertIsNone(
            self.database.get_user_by_username("unknown"),
        )

    def test_persistence(self) -> None:
        """Preserve accounts across database instances."""
        user_id = self._create_user()

        database = Database(self.path)

        self.assertIsNotNone(database.get_user_by_id(user_id))


if __name__ == "__main__":
    unittest.main()
