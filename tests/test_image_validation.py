"""Test image attachment validation."""

import unittest
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

from shared.image_validation import (
    MAX_IMAGE_BYTES,
    MAX_IMAGE_DIMENSION,
    read_image,
    validate_image,
)


def create_image(
    image_format: str = "PNG",
    size: tuple[int, int] = (32, 32),
) -> bytes:
    """Create an image for validation tests."""
    with BytesIO() as buffer:
        with Image.new("RGB", size, "green") as image:
            image.save(buffer, format=image_format)

        return buffer.getvalue()


class ImageValidationTests(unittest.TestCase):
    """Test supported image formats and attachment restrictions."""

    def test_png(self) -> None:
        """Accept a valid PNG image."""
        self.assertEqual(
            validate_image(create_image("PNG")),
            ".png",
        )

    def test_jpeg(self) -> None:
        """Accept a valid JPEG image."""
        self.assertEqual(
            validate_image(create_image("JPEG")),
            ".jpg",
        )

    def test_invalid_content(self) -> None:
        """Reject content that is not an image."""
        with self.assertRaises(ValueError):
            validate_image(b"Not an image")

    def test_empty_content(self) -> None:
        """Reject empty image content."""
        with self.assertRaises(ValueError):
            validate_image(b"")

    def test_unsupported_format(self) -> None:
        """Reject unsupported image formats."""
        with self.assertRaises(ValueError):
            validate_image(create_image("GIF"))

    def test_file_size(self) -> None:
        """Reject attachments exceeding the file size limit."""
        with self.assertRaises(ValueError):
            validate_image(b"x" * (MAX_IMAGE_BYTES + 1))

    def test_image_dimensions(self) -> None:
        """Reject images exceeding the dimension limit."""
        content = create_image(
            size=(MAX_IMAGE_DIMENSION + 1, 16),
        )

        with self.assertRaises(ValueError):
            validate_image(content)

    def test_corrupted_image(self) -> None:
        """Reject incomplete image files."""
        content = create_image()[:30]

        with self.assertRaises(ValueError):
            validate_image(content)

    def test_read_image(self) -> None:
        """Read and validate an image from a local file."""
        with TemporaryDirectory() as directory:
            path = Path(directory) / "photo.png"
            content = create_image()

            path.write_bytes(content)

            self.assertEqual(
                read_image(path),
                (content, ".png"),
            )


if __name__ == "__main__":
    unittest.main()
