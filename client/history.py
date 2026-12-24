"""Manage persistent local conversation history using JSON Lines."""

import json
from base64 import b64decode, b64encode
from binascii import Error
from datetime import datetime
from pathlib import Path

from shared.encrypted_message import message_metadata
from shared.image_validation import MAX_IMAGE_BYTES, validate_image
from shared.message_validation import (
    validate_identifier,
    validate_message,
)

ROOT_DIR = Path(__file__).resolve().parents[1]
HISTORY_DIR = ROOT_DIR / "data" / "history"


class HistoryStore:
    """Manage persistent message records for one account."""

    def __init__(
        self, user_id: str, root: Path = HISTORY_DIR,
    ) -> None:
        """Initialize and load the account's message history.

        Args:
            user_id: Permanent identifier of the authenticated account.
            root: Root directory containing account history files.
        """
        validate_identifier(user_id, "user ID")

        self.user_id = user_id
        self.path = root / user_id / "messages.jsonl"
        self._messages: dict[str, dict[str, object]] = {}

        self._load()

    def _validate_record(
        self, message: object,
    ) -> dict[str, object]:
        """Validate a message and verify account participation."""
        if not isinstance(message, dict):
            raise ValueError("Invalid history record.")

        content = message.get("content")

        if isinstance(content, bytes):
            metadata = message_metadata(message)
            validate_image(content)

            record = {
                **metadata,
                "content": content,
            }
        else:
            record = validate_message(message)

        if self.user_id not in (
            record["sender_id"], record["recipient_id"],
        ):
            raise ValueError("Message does not belong to this account.")

        return record

    @staticmethod
    def _serialize_record(
        record: dict[str, object],
    ) -> dict[str, object]:
        """Convert a message into a JSON-compatible record."""
        content = record["content"]

        if isinstance(content, bytes):
            return {
                **record,
                "content_type": "image",
                "content": b64encode(content).decode("ascii"),
            }

        return record.copy()


    @staticmethod
    def _deserialize_record(
        record: object,
    ) -> dict[str, object]:
        """Restore a message from its stored JSON representation."""
        if not isinstance(record, dict):
            raise ValueError("Invalid history record.")

        result = record.copy()

        if "content_type" not in result:
            if not isinstance(result.get("content"), str):
                raise ValueError("Invalid text history content.")

            return result

        if result.pop("content_type") != "image":
            raise ValueError("Unsupported history content type.")

        content = result.get("content")
        max_encoded_length = 4 * ((MAX_IMAGE_BYTES + 2) // 3)

        if (
            not isinstance(content, str)
            or len(content) > max_encoded_length
        ):
            raise ValueError("Invalid image history content.")

        try:
            result["content"] = b64decode(content, validate=True)
        except (Error, ValueError) as error:
            raise ValueError("Invalid image encoding.") from error

        return result

    def _load(self) -> None:
        """Load existing message records from the history file."""
        if not self.path.exists():
            return

        with self.path.open(encoding="utf-8") as file:
            for number, line in enumerate(file, start=1):
                try:
                    stored = self._deserialize_record(json.loads(line))
                    record = self._validate_record(stored)
                except ValueError as error:
                    raise ValueError(
                        f"Invalid history record at line {number}."
                    ) from error

                self._messages[record["message_id"]] = record

    def append(self, message: dict[str, object]) -> bool:
        """Append a validated message to persistent history.

        Args:
            message: Sent or received message.

        Returns:
            True if saved, False if already present.

        Raises:
            ValueError: If the message is invalid.
            OSError: If the history file cannot be written.
        """
        record = self._validate_record(message)
        message_id = record["message_id"]

        if message_id in self._messages:
            if self._messages[message_id] != record:
                raise ValueError("Conflicting message identifier.")

            return False

        self.path.parent.mkdir(parents=True, exist_ok=True)

        stored = self._serialize_record(record)

        with self.path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(stored, ensure_ascii=False) + "\n")

        self._messages[message_id] = record

        return True

    def load_conversation(
        self, contact_id: str,
    ) -> list[dict[str, object]]:
        """Retrieve messages exchanged with a specific contact.

        Args:
            contact_id: Permanent identifier of the contact.

        Returns:
            Conversation messages ordered by timestamp.
        """
        validate_identifier(contact_id, "contact ID")

        messages = [
            record.copy()
            for record in self._messages.values()
            if {record["sender_id"], record["recipient_id"]}
            == {self.user_id, contact_id}
        ]

        return sorted(
            messages,
            key=lambda record: datetime.fromisoformat(
                record["timestamp"],
            ),
        )

    def contact_ids(self) -> list[str]:
        """Retrieve identifiers from stored conversations.

        Returns:
            Unique contact identifiers found in message history.
        """
        contacts = set()

        for message in self._messages.values():
            contacts.add(message["sender_id"])
            contacts.add(message["recipient_id"])

        contacts.discard(self.user_id)

        return sorted(contacts)
