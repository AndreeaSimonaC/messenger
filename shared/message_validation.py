"""Validate text messages and their shared metadata."""

from datetime import datetime, timedelta
from unicodedata import category
from uuid import UUID

MAX_TEXT_LENGTH = 4000

MESSAGE_FIELDS = (
    "message_id",
    "sender_id",
    "recipient_id",
    "timestamp",
    "content",
)


def validate_identifier(value: object, field: str) -> str:
    """Validate a canonical UUID4 identifier.

    Args:
        value: Identifier to validate.
        field: Field name used in validation errors.

    Returns:
        Validated identifier.

    Raises:
        ValueError: If the identifier is invalid.
    """
    if not isinstance(value, str):
        raise ValueError(f"Invalid {field}.")

    try:
        identifier = UUID(value)
    except ValueError as error:
        raise ValueError(f"Invalid {field}.") from error

    if identifier.version != 4 or str(identifier) != value:
        raise ValueError(f"Invalid {field}.")

    return value


def validate_content(value: object) -> str:
    """Validate text message content without modifying it.

    Args:
        value: Message content to validate.

    Returns:
        Original validated text.

    Raises:
        ValueError: If the text violates message requirements.
    """
    if not isinstance(value, str):
        raise ValueError("Invalid message content.")

    if not value.strip():
        raise ValueError("Message cannot be empty.")

    if len(value) > MAX_TEXT_LENGTH:
        raise ValueError("Message is too long.")

    try:
        value.encode("utf-8")
    except UnicodeError as error:
        raise ValueError("Invalid message encoding.") from error

    if any(
        category(char) == "Cc" and char not in "\n\r\t"
        for char in value
    ):
        raise ValueError("Invalid control characters.")

    return value


def validate_timestamp(value: object) -> str:
    """Validate an ISO 8601 timestamp expressed in UTC.

    Args:
        value: Timestamp to validate.

    Returns:
        Original validated timestamp.

    Raises:
        ValueError: If the timestamp is invalid or not in UTC.
    """
    if not isinstance(value, str):
        raise ValueError("Invalid message timestamp.")

    try:
        timestamp = datetime.fromisoformat(value)
    except ValueError as error:
        raise ValueError("Invalid message timestamp.") from error

    if timestamp.utcoffset() != timedelta(0):
        raise ValueError("Message timestamp must use UTC.")

    return value


def validate_message(value: object) -> dict[str, str]:
    """Validate the structure and metadata of a text message.

    Args:
        value: Complete message received from the server.

    Returns:
        Dictionary containing validated message fields.

    Raises:
        ValueError: If any message field is invalid.
    """
    if not isinstance(value, dict):
        raise ValueError("Invalid message structure.")

    if set(value) != set(MESSAGE_FIELDS):
        raise ValueError("Invalid message fields.")

    message = {
        "message_id": validate_identifier(
            value["message_id"], "message ID",
        ),
        "sender_id": validate_identifier(
            value["sender_id"], "sender ID",
        ),
        "recipient_id": validate_identifier(
            value["recipient_id"], "recipient ID",
        ),
        "timestamp": validate_timestamp(value["timestamp"]),
        "content": validate_content(value["content"]),
    }

    if message["sender_id"] == message["recipient_id"]:
        raise ValueError("Invalid message participants.")

    return message
