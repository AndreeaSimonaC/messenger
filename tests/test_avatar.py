"""Test avatar preparation and server-side validation."""

import base64
import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

from shared.avatar import (
    AVATAR_SIZE,
    MAX_ENCODED_LENGTH,
    MAX_SOURCE_BYTES,
    AvatarError,
    prepare_avatar,
    validate_avatar,
)


class AvatarTests(unittest.TestCase):
    """Verify image preparation, size limits and validation."""

    def setUp(self) -> None:
        """Create an isolated directory for test images."""
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name)

    def test_prepare_png(self) -> None:
        """Verify normalization of a rectangular PNG image."""
        path = self.path / "avatar.png"

        with Image.new("RGB", (800, 400), "green") as image:
            image.save(path)

        encoded = prepare_avatar(path)
        data = base64.b64decode(encoded)

        with Image.open(BytesIO(data)) as image:
            self.assertEqual(image.size, (AVATAR_SIZE, AVATAR_SIZE))
            self.assertEqual(image.format, "PNG")
            self.assertEqual(image.mode, "RGBA")

    def test_prepare_jpeg(self) -> None:
        """Verify conversion of JPEG images to PNG."""
        path = self.path / "avatar.jpg"

        with Image.new("RGB", (400, 800), "blue") as image:
            image.save(path)

        encoded = prepare_avatar(path)

        with Image.open(BytesIO(base64.b64decode(encoded))) as image:
            self.assertEqual(image.format, "PNG")
            self.assertEqual(image.size, (AVATAR_SIZE, AVATAR_SIZE))

    def test_validate_avatar(self) -> None:
        """Verify acceptance of a correctly prepared avatar."""
        path = self.path / "avatar.png"

        with Image.new("RGBA", (96, 96), "green") as image:
            image.save(path)

        encoded = prepare_avatar(path)
        validated = validate_avatar(encoded)

        self.assertEqual(encoded, validated)

    def test_remove_avatar(self) -> None:
        """Verify that an empty string removes a profile image."""
        self.assertEqual(validate_avatar(""), "")

    def test_invalid_base64(self) -> None:
        """Reject avatar values containing invalid Base64."""
        with self.assertRaises(AvatarError):
            validate_avatar("invalid!!")

    def test_invalid_dimensions(self) -> None:
        """Reject images with incorrect avatar dimensions."""
        output = BytesIO()

        with Image.new("RGB", (200, 200), "red") as image:
            image.save(output, format="PNG")

        encoded = base64.b64encode(output.getvalue()).decode("ascii")

        with self.assertRaises(AvatarError):
            validate_avatar(encoded)

    def test_invalid_image(self) -> None:
        """Reject files that do not contain valid image data."""
        path = self.path / "invalid.png"
        path.write_text("Not an image", encoding="utf-8")

        with self.assertRaises(AvatarError):
            prepare_avatar(path)

    def test_large_source_file(self) -> None:
        """Reject source files exceeding the permitted size."""
        path = self.path / "large.png"
        path.write_bytes(b"x" * (MAX_SOURCE_BYTES + 1))

        with self.assertRaises(AvatarError):
            prepare_avatar(path)

    def test_large_encoded_avatar(self) -> None:
        """Reject encoded avatars exceeding the permitted size."""
        with self.assertRaises(AvatarError):
            validate_avatar("A" * (MAX_ENCODED_LENGTH + 1))

    def test_missing_file(self) -> None:
        """Reject a nonexistent profile image file."""
        with self.assertRaises(AvatarError):
            prepare_avatar(self.path / "missing.png")


if __name__ == "__main__":
    unittest.main()
