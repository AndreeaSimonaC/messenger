"""Manage persistent local conversation history using JSON Lines."""

import json
from datetime import datetime
from pathlib import Path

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
        self._messages: dict[str, dict[str, str]] = {}

        self._load()

    def _validate_record(
        self, message: object,
    ) -> dict[str, str]:
        """Validate a message and verify account participation.

        Args:
            message: Message record to validate.

        Returns:
            Validated message record.

        Raises:
            ValueError: If the record is invalid or unrelated.
        """
        record = validate_message(message)

        if self.user_id not in (
            record["sender_id"], record["recipient_id"],
        ):
            raise ValueError("Message does not belong to this account.")

        return record

    def _load(self) -> None:
        """Load existing message records from the history file."""
        if not self.path.exists():
            return

        with self.path.open(encoding="utf-8") as file:
            for number, line in enumerate(file, start=1):
                try:
                    record = self._validate_record(json.loads(line))
                except ValueError as error:
                    raise ValueError(
                        f"Invalid history record at line {number}."
                    ) from error

                self._messages[record["message_id"]] = record

    def append(self, message: dict[str, str]) -> bool:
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

        with self.path.open("a", encoding="utf-8") as file:
            file.write(json.dumps(record, ensure_ascii=False) + "\n")

        self._messages[message_id] = record

        return True

    def load_conversation(
        self, contact_id: str,
    ) -> list[dict[str, str]]:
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
