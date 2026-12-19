"""Test persistent message history and account isolation."""

import unittest
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from client.history import HistoryStore


class HistoryTests(unittest.TestCase):
    """Verify local message history functionality."""

    def setUp(self) -> None:
        """Create isolated temporary history storage."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)

        self.root = Path(directory.name)

        self.alice = str(uuid4())
        self.bob = str(uuid4())
        self.charlie = str(uuid4())

        self.history = HistoryStore(self.alice, self.root)

    def _message(
        self, sender: str, recipient: str,
        content: str = "Hello!",
    ) -> dict[str, str]:
        """Create a valid test message.

        Args:
            sender: Sender account identifier.
            recipient: Recipient account identifier.
            content: Message content.

        Returns:
            Valid message record.
        """
        return {
            "message_id": str(uuid4()),
            "sender_id": sender,
            "recipient_id": recipient,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "content": content,
        }

    def test_persistence(self) -> None:
        """Verify that messages survive history reinitialization."""
        message = self._message(self.alice, self.bob)

        self.assertTrue(self.history.append(message))

        restored = HistoryStore(self.alice, self.root)

        self.assertEqual(
            restored.load_conversation(self.bob), [message],
        )

    def test_incoming_and_outgoing(self) -> None:
        """Verify storage of sent and received messages."""
        outgoing = self._message(self.alice, self.bob)
        incoming = self._message(self.bob, self.alice)

        self.history.append(outgoing)
        self.history.append(incoming)

        self.assertEqual(
            self.history.load_conversation(self.bob),
            [outgoing, incoming],
        )

    def test_contact_filtering(self) -> None:
        """Verify that conversations remain separated."""
        first = self._message(self.alice, self.bob)
        second = self._message(self.alice, self.charlie)

        self.history.append(first)
        self.history.append(second)

        self.assertEqual(
            self.history.load_conversation(self.bob), [first],
        )
        self.assertEqual(
            self.history.load_conversation(self.charlie), [second],
        )

    def test_account_isolation(self) -> None:
        """Verify that accounts maintain independent history files."""
        message = self._message(self.alice, self.bob)

        self.history.append(message)

        other = HistoryStore(self.bob, self.root)

        self.assertNotEqual(self.history.path, other.path)
        self.assertEqual(other.load_conversation(self.alice), [])

        other.append(message)

        self.assertEqual(
            other.load_conversation(self.alice), [message],
        )

    def test_duplicate_message(self) -> None:
        """Verify that duplicate messages are not saved twice."""
        message = self._message(self.alice, self.bob)

        self.assertTrue(self.history.append(message))
        self.assertFalse(self.history.append(message))

        restored = HistoryStore(self.alice, self.root)

        self.assertFalse(restored.append(message))
        self.assertEqual(
            restored.load_conversation(self.bob), [message],
        )

    def test_unrelated_message(self) -> None:
        """Reject messages unrelated to the current account."""
        message = self._message(self.bob, self.charlie)

        with self.assertRaises(ValueError):
            self.history.append(message)

    def test_unicode_content(self) -> None:
        """Verify preservation of Unicode and multiline content."""
        message = self._message(
            self.alice, self.bob, "sal 😊\ncmf",
        )

        self.history.append(message)

        restored = HistoryStore(self.alice, self.root)

        self.assertEqual(
            restored.load_conversation(self.bob), [message],
        )

    def test_empty_history(self) -> None:
        """Verify that a new account has an empty history."""
        self.assertEqual(
            self.history.load_conversation(self.bob), [],
        )

    def test_invalid_identifier(self) -> None:
        """Reject invalid identifiers used as directory names."""
        with self.assertRaises(ValueError):
            HistoryStore("../invalid", self.root)

    def test_history_contacts(self) -> None:
        """Retrieve contacts from persistent message records."""
        self.history.append(
            self._message(self.alice, self.bob),
        )
        self.history.append(
            self._message(self.charlie, self.alice),
        )
        self.history.append(
            self._message(self.bob, self.alice),
        )

        restored = HistoryStore(self.alice, self.root)

        self.assertEqual(
            restored.contact_ids(),
            sorted([self.bob, self.charlie]),
        )

if __name__ == "__main__":
    unittest.main()
