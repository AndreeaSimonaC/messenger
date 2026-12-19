"""Test persistent account profiles and avatar updates."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

from server.auth import AuthenticationError, AuthService
from server.database import Database
from shared.avatar import prepare_avatar


class ProfileTests(unittest.TestCase):
    """Verify profile storage, validation and persistence."""

    def setUp(self) -> None:
        """Create an isolated database and test account."""
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)

        self.path = Path(self.directory.name)
        self.database = Database(self.path / "test.db")
        self.auth = AuthService(self.database)

        self.user_id = self.database.create_user(
            "andreea", "Andreea",
            "andreea@example.com", "test_hash",
        )

        image_path = self.path / "avatar.png"

        with Image.new("RGB", (200, 200), "green") as image:
            image.save(image_path)

        self.avatar = prepare_avatar(image_path)

    def test_default_profile(self) -> None:
        """Verify the default profile of a newly created account."""
        profile = self.auth.get_profile(self.user_id)

        self.assertEqual(profile["username"], "andreea")
        self.assertEqual(profile["display_name"], "Andreea")
        self.assertEqual(profile["avatar"], "")

    def test_update_display_name(self) -> None:
        """Verify that the public display name can be changed."""
        profile = self.auth.update_profile(
            self.user_id, "Andreea 2000", "",
        )

        self.assertEqual(profile["display_name"], "Andreea 2000")
        self.assertEqual(profile["username"], "andreea")

    def test_update_avatar(self) -> None:
        """Verify that a valid avatar can be stored."""
        profile = self.auth.update_profile(
            self.user_id, "Andreea", self.avatar,
        )

        self.assertEqual(profile["avatar"], self.avatar)

    def test_remove_avatar(self) -> None:
        """Verify restoration of the default profile image."""
        self.auth.update_profile(
            self.user_id, "Andreea", self.avatar,
        )

        profile = self.auth.update_profile(
            self.user_id, "Andreea", "",
        )

        self.assertEqual(profile["avatar"], "")

    def test_empty_display_name(self) -> None:
        """Reject a profile without a valid display name."""
        with self.assertRaises(AuthenticationError):
            self.auth.update_profile(self.user_id, "   ", "")

    def test_long_display_name(self) -> None:
        """Reject display names exceeding the permitted length."""
        with self.assertRaises(AuthenticationError):
            self.auth.update_profile(self.user_id, "a" * 65, "")

    def test_invalid_display_name(self) -> None:
        """Reject control characters in display names."""
        with self.assertRaises(AuthenticationError):
            self.auth.update_profile(self.user_id, "Hello\nWorld", "")

    def test_invalid_avatar(self) -> None:
        """Reject invalid avatars without changing the profile."""
        with self.assertRaises(AuthenticationError):
            self.auth.update_profile(
                self.user_id, "New name", "invalid!!",
            )

        profile = self.auth.get_profile(self.user_id)

        self.assertEqual(profile["display_name"], "Andreea")
        self.assertEqual(profile["avatar"], "")

    def test_profile_privacy(self) -> None:
        """Verify that public profiles exclude private account data."""
        profile = self.auth.get_profile(self.user_id)

        self.assertEqual(set(profile), {
            "user_id",
            "username",
            "display_name",
            "status_message",
            "avatar",
        })

    def test_profile_preserves_status_message(self) -> None:
        """Verify that profile updates preserve personal messages."""
        self.auth.set_status_message(
            self.user_id, "Back to 2006!",
        )

        profile = self.auth.update_profile(
            self.user_id, "New name", self.avatar,
        )

        self.assertEqual(
            profile["status_message"], "Back to 2006!",
        )

    def test_profile_persistence(self) -> None:
        """Verify profile persistence after reopening the database."""
        self.auth.update_profile(
            self.user_id, "Andreea 2000", self.avatar,
        )

        database = Database(self.path / "test.db")
        auth = AuthService(database)

        profile = auth.get_profile(self.user_id)

        self.assertEqual(profile["display_name"], "Andreea 2000")
        self.assertEqual(profile["avatar"], self.avatar)

    def test_unknown_account(self) -> None:
        """Reject profile updates for nonexistent accounts."""
        with self.assertRaises(AuthenticationError):
            self.auth.update_profile(
                "unknown", "Unknown user", "",
            )


if __name__ == "__main__":
    unittest.main()
