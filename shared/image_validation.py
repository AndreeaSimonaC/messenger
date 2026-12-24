"""Validate images exchanged between messenger clients."""

from io import BytesIO
from pathlib import Path

from PIL import Image

MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_IMAGE_DIMENSION = 4096

IMAGE_FORMATS = {
    "PNG": ".png",
    "JPEG": ".jpg",
}


def validate_image(content: bytes) -> str:
    """Validate image content and return its file extension."""
    if not isinstance(content, bytes) or not content:
        raise ValueError("Invalid image content.")

    if len(content) > MAX_IMAGE_BYTES:
        raise ValueError("Image exceeds the maximum file size.")

    try:
        with Image.open(BytesIO(content)) as image:
            if (
                image.format is None
                or image.format not in IMAGE_FORMATS
            ):
                raise ValueError("Unsupported image format.")

            if (
                image.width > MAX_IMAGE_DIMENSION
                or image.height > MAX_IMAGE_DIMENSION
            ):
                raise ValueError("Image dimensions are too large.")

            if getattr(image, "is_animated", False):
                raise ValueError("Animated attachments are not supported.")

            extension = IMAGE_FORMATS[image.format]

            image.verify()

        with Image.open(BytesIO(content)) as image:
            image.load()

    except (
        OSError,
        SyntaxError,
        Image.DecompressionBombError,
    ) as error:
        raise ValueError("Invalid or corrupted image.") from error

    return extension


def read_image(path: Path) -> tuple[bytes, str]:
    """Read and validate a local image before transmission."""
    with path.open("rb") as file:
        content = file.read(MAX_IMAGE_BYTES + 1)

    extension = validate_image(content)

    return content, extension
