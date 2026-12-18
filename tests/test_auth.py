"""Test Port2K account registration and authentication."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from server.auth import AuthenticationError, AuthService
from server.database import Database

TEST_PASSWORD = "Port2K_Test_Password_2000"


class AuthTests(unittest.TestCase):
    """Verify account validation and credential verification."""

    def setUp(self) -> None:
        """Create an isolated authentication service for each test."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)

        path = Path(directory.name) / "test.db"

        self.database = Database(path)
        self.auth = AuthService(self.database)

    def _register_user(self) -> str:
        """Register a sample account for authentication tests.

        Returns:
            Permanent identifier of the sample account.
        """
        return self.auth.register(
            "andreea", "Andreea",
            "andreea@example.com", TEST_PASSWORD,
        )

    def test_registration(self) -> None:
        """Verify successful registration and password hashing."""
        user_id = self._register_user()

        user = self.database.get_user_by_id(user_id)

        self.assertIsNotNone(user)
        self.assertNotEqual(user["password_hash"], TEST_PASSWORD)
        self.assertTrue(user["password_hash"].startswith("$argon2id$"))

    def test_successful_login(self) -> None:
        """Verify authentication using valid credentials."""
        user_id = self._register_user()

        user = self.auth.authenticate("ANDREEA", TEST_PASSWORD)

        self.assertEqual(user["user_id"], user_id)
        self.assertEqual(user["username"], "andreea")
        self.assertNotIn("password_hash", user)

    def test_incorrect_password(self) -> None:
        """Reject authentication using an incorrect password."""
        self._register_user()

        with self.assertRaises(AuthenticationError):
            self.auth.authenticate("andreea", "incorrect_password")

    def test_unknown_username(self) -> None:
        """Reject authentication for an unknown account."""
        with self.assertRaises(AuthenticationError):
            self.auth.authenticate("unknown", TEST_PASSWORD)

    def test_duplicate_account(self) -> None:
        """Reject duplicate account registration."""
        self._register_user()

        with self.assertRaises(AuthenticationError):
            self._register_user()

    def test_invalid_username(self) -> None:
        """Reject usernames containing invalid characters."""
        with self.assertRaises(AuthenticationError):
            self.auth.register(
                "a!", "Andreea",
                "andreea@example.com", TEST_PASSWORD,
            )

    def test_invalid_email(self) -> None:
        """Reject registration using an invalid email address."""
        with self.assertRaises(AuthenticationError):
            self.auth.register(
                "andreea", "Andreea",
                "invalid-email", TEST_PASSWORD,
            )

    def test_short_password(self) -> None:
        """Reject passwords shorter than the minimum length."""
        with self.assertRaises(AuthenticationError):
            self.auth.register(
                "andreea", "Andreea",
                "andreea@example.com", "short",
            )

    def test_empty_display_name(self) -> None:
        """Reject registration without a display name."""
        with self.assertRaises(AuthenticationError):
            self.auth.register(
                "andreea", " ",
                "andreea@example.com", TEST_PASSWORD,
            )

    def test_unique_password_hashes(self) -> None:
        """Generate different hashes for identical passwords."""
        first_id = self._register_user()

        second_id = self.auth.register(
            "another", "Another User",
            "another@example.com", TEST_PASSWORD,
        )

        first = self.database.get_user_by_id(first_id)
        second = self.database.get_user_by_id(second_id)

        self.assertIsNotNone(first)
        self.assertIsNotNone(second)
        self.assertNotEqual(
            first["password_hash"], second["password_hash"],
        )

    def test_password_without_letter(self) -> None:
        """Reject passwords without letters."""
        with self.assertRaises(AuthenticationError):
            self.auth.register(
                "andreea", "Andreea",
                "andreea@example.com", "1234567!",
            )

    def test_password_without_number(self) -> None:
        """Reject passwords without numbers."""
        with self.assertRaises(AuthenticationError):
            self.auth.register(
                "andreea", "Andreea",
                "andreea@example.com", "Password!",
            )

    def test_password_without_special_character(self) -> None:
        """Reject passwords without special characters."""
        with self.assertRaises(AuthenticationError):
            self.auth.register(
                "andreea", "Andreea",
                "andreea@example.com", "Password123",
            )

if __name__ == "__main__":
    unittest.main()
