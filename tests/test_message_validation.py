"""Test text message validation and recipient restrictions."""

import socket
import unittest
from uuid import uuid4

from client.message_crypto import encrypt_text_message
from client.network import MessengerClient
from shared.message_validation import (
    validate_content,
    validate_identifier,
    validate_message,
    validate_timestamp,
)
from shared.protocol import send_message


class MessageValidationTests(unittest.TestCase):
    """Verify valid messages and rejection of malformed messages."""

    def setUp(self) -> None:
        """Create a valid message for each test."""
        self.message = {
            "message_id": str(uuid4()),
            "sender_id": str(uuid4()),
            "recipient_id": str(uuid4()),
            "timestamp": "2026-12-19T10:00:00+00:00",
            "content": "Bună! ❤️\nWelcome back, stranger!",
        }

    def test_valid_message(self) -> None:
        """Verify that valid Unicode messages remain unchanged."""
        self.assertEqual(
            validate_message(self.message),
            self.message,
        )

    def test_invalid_identifiers(self) -> None:
        """Reject invalid or noncanonical UUID identifiers."""
        for value in (None, 123, "", "invalid"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    validate_identifier(value, "message ID")

        with self.assertRaises(ValueError):
            validate_identifier(
                self.message["message_id"].upper(),
                "message ID",
            )

    def test_invalid_timestamps(self) -> None:
        """Reject malformed timestamps and non-UTC values."""
        values = (
            None,
            "",
            "yesterday",
            "2026-12-19T10:00:00",
            "2026-12-19T10:00:00+02:00",
        )

        for value in values:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    validate_timestamp(value)

    def test_invalid_content(self) -> None:
        """Reject invalid, empty or oversized message content."""
        values = (
            None,
            123,
            "",
            "   ",
            "a" * 4001,
            "Hello\x00World",
            "\ud800",
        )

        for value in values:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    validate_content(value)

    def test_unexpected_fields(self) -> None:
        """Reject messages containing unexpected or missing fields."""
        self.message["password"] = "unexpected"

        with self.assertRaises(ValueError):
            validate_message(self.message)

        del self.message["password"]
        del self.message["timestamp"]

        with self.assertRaises(ValueError):
            validate_message(self.message)

    def test_identical_participants(self) -> None:
        """Reject messages with identical sender and recipient."""
        self.message["recipient_id"] = self.message["sender_id"]

        with self.assertRaises(ValueError):
            validate_message(self.message)

    def test_wrong_recipient(self) -> None:
        """Reject incoming messages addressed to another account."""
        client = MessengerClient()
        a, b = socket.socketpair()

        with a, b:
            a.settimeout(2)
            b.settimeout(2)

            client._socket = a
            client.user = {"user_id": str(uuid4())}

            send_message(b, {
                "type": "event",
                "event": "message_received",
                "data": encrypt_text_message(
                    bytes(32), self.message,
                ),
            })

            with self.assertRaisesRegex(
                ValueError, "Unexpected message recipient",
            ):
                client.poll_events()

            self.assertIsNone(client.user)
            self.assertIsNone(client._socket)


if __name__ == "__main__":
    unittest.main()
