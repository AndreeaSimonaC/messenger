"""Test persistent pending message storage and delivery confirmation."""

import json
import unittest
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from client.message_crypto import (
    decrypt_image_message,
    decrypt_text_message,
    encrypt_image_message,
    encrypt_text_message,
)
from server.client_registry import ClientRegistry
from server.contacts import ContactService
from server.database import Database
from server.messaging import route_message
from server.session_registry import SessionRegistry
from shared.encrypted_message import (
    ENCRYPTED_IMAGE_PREFIX,
    encode_encrypted_content,
)
from shared.image_validation import MAX_IMAGE_BYTES
from shared.protocol import MAX_MESSAGE_SIZE
from tests.test_image_validation import create_image


class PendingMessageTests(unittest.TestCase):
    """Verify storage and ownership of undelivered messages."""

    def setUp(self) -> None:
        """Create an isolated database and accepted friendship."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)

        self.path = Path(directory.name) / "test.db"
        self.database = Database(self.path)

        self.alice = self.database.create_user(
            "alice", "Alice", "alice@example.com", "test_hash",
        )

        self.bob = self.database.create_user(
            "bob", "Bob", "bob@example.com", "test_hash",
        )

        self.charlie = self.database.create_user(
            "charlie", "Charlie", "charlie@example.com", "test_hash",
        )

        friendship_id = self.database.create_friend_request(
            self.alice, self.bob,
        )

        self.database.respond_to_friend_request(
            friendship_id, self.bob, True,
        )

    def _message(self, recipient_id: str) -> dict[str, str]:
        """Create a valid encrypted pending message."""
        message = {
            "message_id": str(uuid4()),
            "sender_id": self.alice,
            "recipient_id": recipient_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "content": "Hello, stranger!",
        }

        return encrypt_text_message(bytes(32), message)

    def test_persistence(self) -> None:
        """Verify that pending messages survive database reopening."""
        message = self._message(self.bob)

        self.assertTrue(
            self.database.queue_pending_message(message),
        )

        restored = Database(self.path)

        self.assertEqual(
            restored.get_pending_messages(self.bob), [message],
        )

    def test_recipient_isolation(self) -> None:
        """Ensure pending messages are visible only to recipients."""
        message = self._message(self.bob)
        self.database.queue_pending_message(message)

        self.assertEqual(
            self.database.get_pending_messages(self.alice), [],
        )

        self.assertEqual(
            self.database.get_pending_messages(self.charlie), [],
        )

        self.assertEqual(
            self.database.get_pending_messages(self.bob), [message],
        )

    def test_acknowledgment(self) -> None:
        """Verify removal after the recipient confirms delivery."""
        message = self._message(self.bob)
        self.database.queue_pending_message(message)

        self.assertFalse(
            self.database.acknowledge_message(
                self.alice, message["message_id"],
            ),
        )

        self.assertTrue(
            self.database.acknowledge_message(
                self.bob, message["message_id"],
            ),
        )

        self.assertEqual(
            self.database.get_pending_messages(self.bob), [],
        )

    def test_unrelated_recipient(self) -> None:
        """Reject pending messages outside accepted friendships."""
        message = self._message(self.charlie)

        self.assertFalse(
            self.database.queue_pending_message(message),
        )

    def test_blocked_contact(self) -> None:
        """Remove queued messages when a contact becomes blocked."""
        message = self._message(self.bob)
        self.database.queue_pending_message(message)

        self.database.block_user(self.bob, self.alice)

        self.assertEqual(
            self.database.get_pending_messages(self.bob), [],
        )

        self.assertFalse(
            self.database.queue_pending_message(message),
        )

    def test_removed_contact(self) -> None:
        """Remove queued messages after friendship removal."""
        message = self._message(self.bob)
        self.database.queue_pending_message(message)

        self.database.remove_friend(self.alice, self.bob)

        self.assertEqual(
            self.database.get_pending_messages(self.bob), [],
        )

    def test_offline_message_routing(self) -> None:
        """Verify encrypted message routing to offline contacts."""
        sessions = SessionRegistry()
        registry = ClientRegistry()
        contacts = ContactService(self.database, sessions)

        encrypted = self._message(self.bob)

        message = route_message(
            self.alice,
            encrypted,
            contacts,
            sessions,
            registry,
        )

        self.assertEqual(
            self.database.get_pending_messages(self.bob),
            [encrypted],
        )

        self.assertEqual(message, encrypted)

        decrypted = decrypt_text_message(
            bytes(32), message,
        )

        self.assertEqual(
            decrypted["content"], "Hello, stranger!",
        )

    def _image_message(
        self, recipient_id: str,
    ) -> dict[str, str]:
        """Create an encrypted image message."""
        message = {
            "message_id": str(uuid4()),
            "sender_id": self.alice,
            "recipient_id": recipient_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "content": create_image("PNG"),
        }

        return encrypt_image_message(bytes(32), message)
    def test_offline_image_routing(self) -> None:
        """Verify encrypted image delivery to an offline contact."""
        sessions = SessionRegistry()
        registry = ClientRegistry()
        contacts = ContactService(self.database, sessions)

        encrypted = self._image_message(self.bob)

        result = route_message(
            self.alice,
            encrypted,
            contacts,
            sessions,
            registry,
        )

        self.assertEqual(result, encrypted)
        self.assertEqual(
            self.database.get_pending_messages(self.bob),
            [encrypted],
        )

        decrypted = decrypt_image_message(bytes(32), result)

        self.assertEqual(
            decrypted["content"],
            create_image("PNG"),
        )

    def test_image_persistence(self) -> None:
        """Preserve encrypted images across database reopening."""
        message = self._image_message(self.bob)

        self.assertTrue(
            self.database.queue_pending_message(message),
        )

        restored = Database(self.path)

        self.assertEqual(
            restored.get_pending_messages(self.bob),
            [message],
        )

    def test_image_acknowledgment(self) -> None:
        """Remove an image after successful delivery."""
        message = self._image_message(self.bob)
        self.database.queue_pending_message(message)

        self.assertTrue(
            self.database.acknowledge_message(
                self.bob, message["message_id"],
            ),
        )

        self.assertEqual(
            self.database.get_pending_messages(self.bob),
            [],
        )

    def test_blocked_image_delivery(self) -> None:
        """Prevent image delivery between blocked contacts."""
        message = self._image_message(self.bob)
        self.database.queue_pending_message(message)

        self.database.block_user(self.bob, self.alice)

        self.assertEqual(
            self.database.get_pending_messages(self.bob),
            [],
        )

        self.assertFalse(
            self.database.queue_pending_message(message),
        )

    def test_pending_batch_size(self) -> None:
        """Keep large pending batches within the protocol limit."""
        content = encode_encrypted_content(
            bytes(12),
            bytes(MAX_IMAGE_BYTES + 16),
            ENCRYPTED_IMAGE_PREFIX,
        )

        for _ in range(10):
            message = {
                "message_id": str(uuid4()),
                "sender_id": self.alice,
                "recipient_id": self.bob,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "content": content,
            }

            self.assertTrue(
                self.database.queue_pending_message(message),
            )

        delivered = 0

        while True:
            batch = self.database.get_pending_messages(self.bob)

            if not batch:
                break

            response = {
                "type": "pending_messages_success",
                "messages": batch,
            }

            self.assertLessEqual(
                len(json.dumps(response).encode("utf-8")),
                MAX_MESSAGE_SIZE,
            )

            self.assertLess(len(batch), 10)

            for message in batch:
                self.assertTrue(
                    self.database.acknowledge_message(
                        self.bob, message["message_id"],
                    ),
                )

            delivered += len(batch)

        self.assertEqual(delivered, 10)


if __name__ == "__main__":
    unittest.main()
