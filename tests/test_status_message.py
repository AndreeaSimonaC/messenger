"""Test personal status messages and their public visibility."""

import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from server.auth import AuthenticationError, AuthService
from server.contacts import ContactService
from server.database import Database
from server.session_registry import SessionRegistry


class StatusMessageTests(unittest.TestCase):
    """Verify personal status storage, validation and visibility."""

    def setUp(self) -> None:
        """Create an isolated database and two test accounts."""
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)

        self.path = Path(self.directory.name) / "test.db"
        self.database = Database(self.path)
        self.auth = AuthService(self.database)
        self.sessions = SessionRegistry()
        self.contacts = ContactService(self.database, self.sessions)

        self.alice = self.database.create_user(
            "alice", "Alice", "alice@example.com", "test_hash",
        )
        self.bob = self.database.create_user(
            "bob", "Bob", "bob@example.com", "test_hash",
        )

    def test_default_message(self) -> None:
        """Verify that new accounts have an empty status message."""
        self.assertEqual(self.auth.get_status_message(self.alice), "")

    def test_update_message(self) -> None:
        """Verify that a valid personal message can be saved."""
        message = "Back to 2006!"

        result = self.auth.set_status_message(self.alice, message)

        self.assertEqual(result, message)
        self.assertEqual(
            self.auth.get_status_message(self.alice), message,
        )

    def test_unicode_message(self) -> None:
        """Verify that Unicode characters and emojis are preserved."""
        message = "Bună! Listening to music ♫ 💚"

        self.auth.set_status_message(self.alice, message)

        self.assertEqual(
            self.auth.get_status_message(self.alice), message,
        )

    def test_clear_message(self) -> None:
        """Verify that an existing message can be removed."""
        self.auth.set_status_message(self.alice, "Hello!")
        self.auth.set_status_message(self.alice, "")

        self.assertEqual(self.auth.get_status_message(self.alice), "")

    def test_message_length(self) -> None:
        """Verify the maximum personal status message length."""
        self.auth.set_status_message(self.alice, "a" * 100)

        with self.assertRaises(AuthenticationError):
            self.auth.set_status_message(self.alice, "a" * 101)

        self.assertEqual(
            self.auth.get_status_message(self.alice), "a" * 100,
        )

    def test_invalid_characters(self) -> None:
        """Reject control characters in personal status messages."""
        for message in ("Hello\nWorld", "Hello\tWorld", "\x00"):
            with self.subTest(message=message):
                with self.assertRaises(AuthenticationError):
                    self.auth.set_status_message(self.alice, message)

    def test_persistence(self) -> None:
        """Verify persistence after reopening the database."""
        self.auth.set_status_message(self.alice, "Still online!")

        database = Database(self.path)
        auth = AuthService(database)

        self.assertEqual(
            auth.get_status_message(self.alice), "Still online!",
        )

    def test_friend_visibility(self) -> None:
        """Verify that only visible online friends expose messages."""
        friendship_id = self.database.create_friend_request(
            self.alice, self.bob,
        )

        self.database.respond_to_friend_request(
            friendship_id, self.bob, True,
        )

        self.auth.set_status_message(self.alice, "Hello from 2000!")

        self.sessions.register("client-alice", {
            "user_id": self.alice,
            "username": "alice",
            "display_name": "Alice",
            "status": "Available",
        })

        for status in ("Available", "Busy", "Away"):
            with self.subTest(status=status):
                self.sessions.update_status(
                    self.alice, "client-alice", status,
                )

                friends = self.contacts.get_friends_with_presence(
                    self.bob,
                )

                self.assertEqual(
                    friends[0]["status_message"], "Hello from 2000!",
                )

        self.sessions.update_status(
            self.alice, "client-alice", "Invisible",
        )

        friends = self.contacts.get_friends_with_presence(self.bob)

        self.assertEqual(friends[0]["status"], "Offline")
        self.assertEqual(friends[0]["status_message"], "")

        self.sessions.unregister(self.alice, "client-alice")

        friends = self.contacts.get_friends_with_presence(self.bob)

        self.assertEqual(friends[0]["status_message"], "")

    def test_non_friend_visibility(self) -> None:
        """Verify that non-friends cannot retrieve personal messages."""
        self.auth.set_status_message(self.alice, "Private message")

        self.assertEqual(
            self.contacts.get_friends_with_presence(self.bob), [],
        )

    def test_database_migration(self) -> None:
        """Verify migration without losing existing account data."""
        path = Path(self.directory.name) / "legacy.db"

        with closing(sqlite3.connect(path)) as connection, connection:
            connection.execute("""
                CREATE TABLE users (
                    user_id TEXT PRIMARY KEY NOT NULL,
                    username TEXT COLLATE NOCASE UNIQUE NOT NULL,
                    display_name TEXT NOT NULL,
                    email TEXT COLLATE NOCASE UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
            """)

            connection.execute(
                "INSERT INTO users VALUES (?, ?, ?, ?, ?, ?)",
                (
                    "legacy-id", "legacy", "Legacy User",
                    "legacy@example.com", "test_hash", "2026-01-01",
                ),
            )

        database = Database(path)
        user = database.get_user_by_id("legacy-id")

        self.assertIsNotNone(user)
        self.assertEqual(user["username"], "legacy")
        self.assertEqual(user["status_message"], "")
        self.assertEqual(user["password_hash"], "test_hash")


if __name__ == "__main__":
    unittest.main()
