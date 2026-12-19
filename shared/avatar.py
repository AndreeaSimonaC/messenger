"""Normalize and validate Port2K profile images."""

import base64
import binascii
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageOps

AVATAR_SIZE = 96
MAX_SOURCE_BYTES = 5 * 1024 * 1024
MAX_SOURCE_DIMENSION = 4096
MAX_AVATAR_BYTES = 48 * 1024
MAX_ENCODED_LENGTH = 4 * ((MAX_AVATAR_BYTES + 2) // 3)


class AvatarError(ValueError):
    """Represent an invalid or unsupported profile image."""


def _encode_png(image: Image.Image) -> str:
    """Encode an image as a metadata-free Base64 PNG.

    Args:
        image: Prepared profile image.

    Returns:
        Base64 representation of the PNG.
    """
    image = image.convert("RGBA")
    image.info.clear()

    output = BytesIO()
    image.save(output, format="PNG", optimize=True)
    data = output.getvalue()

    if len(data) > MAX_AVATAR_BYTES:
        raise AvatarError("Avatar exceeds the permitted size.")

    return base64.b64encode(data).decode("ascii")


def prepare_avatar(path: Path) -> str:
    """Load, crop and normalize a selected profile image.

    Args:
        path: Path to a PNG, JPEG or WebP image.

    Returns:
        Base64-encoded square profile image.

    Raises:
        AvatarError: If the source image is invalid or too large.
    """
    try:
        with path.open("rb") as source:
            data = source.read(MAX_SOURCE_BYTES + 1)

        if not data or len(data) > MAX_SOURCE_BYTES:
            raise AvatarError("Select an image no larger than 5 MB.")

        with Image.open(
            BytesIO(data), formats=["PNG", "JPEG", "WEBP"],
        ) as image:
            if max(image.size) > MAX_SOURCE_DIMENSION:
                raise AvatarError("Image dimensions exceed 4096 pixels.")

            if getattr(image, "n_frames", 1) != 1:
                raise AvatarError("Animated avatars are not supported.")

            oriented = ImageOps.exif_transpose(image)

            normalized = ImageOps.fit(
                oriented.convert("RGBA"),
                (AVATAR_SIZE, AVATAR_SIZE),
                method=Image.Resampling.LANCZOS,
            )

            return _encode_png(normalized)

    except AvatarError:
        raise
    except (OSError, ValueError, Image.DecompressionBombError) as error:
        raise AvatarError("Unable to read the selected image.") from error


def validate_avatar(value: str) -> str:
    """Validate and re-encode an avatar received from a client.

    Args:
        value: Base64 PNG or an empty string to remove the avatar.

    Returns:
        Normalized Base64 PNG or an empty string.

    Raises:
        AvatarError: If the avatar is invalid or exceeds size limits.
    """
    if not isinstance(value, str) or len(value) > MAX_ENCODED_LENGTH:
        raise AvatarError("Invalid avatar size.")

    if not value:
        return ""

    try:
        data = base64.b64decode(value, validate=True)

        if not data or len(data) > MAX_AVATAR_BYTES:
            raise AvatarError("Invalid avatar size.")

        with Image.open(BytesIO(data), formats=["PNG"]) as image:
            if image.size != (AVATAR_SIZE, AVATAR_SIZE):
                raise AvatarError("Invalid avatar dimensions.")

            if getattr(image, "n_frames", 1) != 1:
                raise AvatarError("Animated avatars are not supported.")

            image.load()

            return _encode_png(image)

    except AvatarError:
        raise
    except (
        OSError, ValueError, binascii.Error, Image.DecompressionBombError,
    ) as error:
        raise AvatarError("Invalid avatar image.") from error
