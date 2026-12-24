"""Test encrypted multimedia delivery through TLS."""

import random
import socket
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

from client.history import HistoryStore
from client.network import MessengerClient, RequestError
from server.auth import AuthService
from server.client_registry import ClientRegistry
from server.contacts import ContactService
from server.database import Database
from server.generate_tls import generate_certificate
from server.login_limiter import LoginLimiter
from server.main import handle_client
from server.session_registry import SessionRegistry
from shared.encrypted_message import (
    ENCRYPTED_IMAGE_PREFIX,
    validate_encrypted_message,
)
from shared.image_validation import MAX_IMAGE_BYTES
from shared.tls import create_server_context
from tests.test_image_validation import create_image


class MultimediaNetworkTests(unittest.TestCase):
    """Verify encrypted image transmission between clients."""

    def setUp(self) -> None:
        """Initialize an isolated TLS messaging environment."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name)

        generate_certificate(self.path)

        self.registry = ClientRegistry()
        self.sessions = SessionRegistry()
        self.limiter = LoginLimiter()

        self.database = Database(self.path / "test.db")
        auth = AuthService(self.database)
        contacts = ContactService(
            self.database, self.sessions,
        )

        tls_context = create_server_context(
            self.path / "server.crt",
            self.path / "server.key",
        )

        self.clients = [
            MessengerClient(
                self.path / "server.crt",
                self.path / f"client_{index}" / "keys",
            )
            for index in range(2)
        ]

        self.workers: list[threading.Thread] = []
        self.addCleanup(self._disconnect_clients)

        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            listener.settimeout(5)

            port = listener.getsockname()[1]

            with ThreadPoolExecutor(max_workers=2) as pool:
                futures = [
                    pool.submit(client.connect, port=port)
                    for client in self.clients
                ]

                for _ in self.clients:
                    connection, address = listener.accept()

                    worker = threading.Thread(
                        target=handle_client,
                        args=(
                            connection,
                            address,
                            self.registry,
                            auth,
                            tls_context,
                            self.sessions,
                            self.limiter,
                            contacts,
                        ),
                        daemon=True,
                    )

                    self.workers.append(worker)
                    worker.start()

                for future in futures:
                    future.result(timeout=5)

        self.alice, self.bob = self.clients
        self.password = "Port2K_Test_Password_2000!"

        self.alice_id = self.alice.signup(
            "alice", "Alice",
            "alice@example.com", self.password,
        )

        self.bob_id = self.bob.signup(
            "bob", "Bob",
            "bob@example.com", self.password,
        )

        self.alice.login("alice", self.password)
        self.bob.login("bob", self.password)

        self.alice.initialize_identity(self.password)
        self.bob.initialize_identity(self.password)

        friendship_id = self.alice.add_contact(self.bob_id)

        self.bob.respond_friend_request(
            friendship_id, True,
        )

        self.image_path = self.path / "attachment.png"
        self.image_path.write_bytes(create_image("PNG"))

    def _disconnect_clients(self) -> None:
        """Disconnect clients and release server workers."""
        for client in self.clients:
            client.disconnect()

        for worker in self.workers:
            worker.join(timeout=5)

        self.assertEqual(self.registry.count(), 0)
        self.assertEqual(self.sessions.count(), 0)

    def _receive_event(
        self, client: MessengerClient, message_id: str,
    ) -> dict[str, object]:
        """Wait for a specific incoming message event."""
        for _ in range(250):
            for event in client.poll_events():
                if event.get("event") != "message_received":
                    continue

                message = event["data"]

                if message["message_id"] == message_id:
                    return message

            threading.Event().wait(0.02)

        self.fail("Expected message event was not received.")

    def test_online_image(self) -> None:
        """Deliver an encrypted image to an online contact."""
        sent = self.alice.send_image(
            self.bob_id, self.image_path,
        )

        self.assertEqual(
            sent["content"], self.image_path.read_bytes(),
        )

        received = self._receive_event(
            self.bob, sent["message_id"],
        )

        self.assertEqual(received, sent)

        stored = self.database.get_pending_messages(
            self.bob_id,
        )

        self.assertEqual(len(stored), 1)
        self.assertEqual(
            validate_encrypted_message(stored[0]),
            stored[0],
        )

        self.assertTrue(
            stored[0]["content"].startswith(
                ENCRYPTED_IMAGE_PREFIX,
            ),
        )

        self.bob.acknowledge_message(sent["message_id"])

        self.assertEqual(
            self.bob.get_pending_messages(), [],
        )

    def test_offline_image(self) -> None:
        """Deliver an image after the recipient signs in."""
        self.bob.logout()

        sent = self.alice.send_image(
            self.bob_id, self.image_path,
        )

        self.bob.login("bob", self.password)
        self.bob.initialize_identity(self.password)

        received = self.bob.get_pending_messages()

        self.assertEqual(received, [sent])

        history = HistoryStore(
            self.bob_id, self.path / "history",
        )

        self.assertTrue(history.append(received[0]))

        self.bob.acknowledge_message(sent["message_id"])

        self.assertEqual(
            self.bob.get_pending_messages(), [],
        )

        restored = HistoryStore(
            self.bob_id, self.path / "history",
        )

        self.assertEqual(
            restored.load_conversation(self.alice_id),
            [sent],
        )

    def test_mixed_messages(self) -> None:
        """Deliver text and images in the same conversation."""
        self.bob.logout()

        first = self.alice.send_message(
            self.bob_id, "Here is a photo!",
        )

        image = self.alice.send_image(
            self.bob_id, self.image_path,
        )

        last = self.alice.send_message(
            self.bob_id, "What do you think?",
        )

        self.bob.login("bob", self.password)
        self.bob.initialize_identity(self.password)

        received = self.bob.get_pending_messages()

        self.assertEqual(
            received, [first, image, last],
        )

        history = HistoryStore(
            self.bob_id, self.path / "history",
        )

        for message in received:
            self.assertTrue(history.append(message))

            self.bob.acknowledge_message(
                message["message_id"],
            )

        self.assertEqual(
            self.bob.get_pending_messages(), [],
        )

        restored = HistoryStore(
            self.bob_id, self.path / "history",
        )

        self.assertEqual(
            restored.load_conversation(self.alice_id),
            [first, image, last],
        )

    def test_invalid_attachment(self) -> None:
        """Reject invalid images without losing the connection."""
        invalid = self.path / "invalid.png"
        invalid.write_bytes(b"Not an image")

        with self.assertRaises(RequestError):
            self.alice.send_image(self.bob_id, invalid)

        self.assertTrue(self.alice.ping())

        self.assertEqual(
            self.database.get_pending_messages(self.bob_id),
            [],
        )

    def test_oversized_attachment(self) -> None:
        """Reject attachments exceeding the file size limit."""
        oversized = self.path / "oversized.png"
        oversized.write_bytes(
            bytes(MAX_IMAGE_BYTES + 1),
        )

        with self.assertRaises(RequestError):
            self.alice.send_image(self.bob_id, oversized)

        self.assertTrue(self.alice.ping())

        self.assertEqual(
            self.database.get_pending_messages(self.bob_id),
            [],
        )

    def test_blocked_contact(self) -> None:
        """Prevent image transmission to a blocked contact."""
        self.bob.block_contact(self.alice_id)

        with self.assertRaises(RequestError):
            self.alice.send_image(
                self.bob_id, self.image_path,
            )

        self.assertEqual(
            self.database.get_pending_messages(self.bob_id),
            [],
        )

    def test_large_image_delivery(self) -> None:
        """Deliver large images in bounded pending batches."""
        size = (1280, 1280)

        pixels = random.Random(42).randbytes(
            size[0] * size[1] * 3,
        )

        image = Image.frombytes("RGB", size, pixels)
        large_path = self.path / "large.png"
        image.save(large_path)

        content = large_path.read_bytes()

        self.assertGreater(
            len(content), MAX_IMAGE_BYTES * 0.9,
        )

        self.assertLessEqual(
            len(content), MAX_IMAGE_BYTES,
        )

        self.bob.logout()

        first = self.alice.send_image(
            self.bob_id, large_path,
        )

        second = self.alice.send_image(
            self.bob_id, large_path,
        )

        self.bob.login("bob", self.password)
        self.bob.initialize_identity(self.password)

        history = HistoryStore(
            self.bob_id, self.path / "history",
        )

        for expected in (first, second):
            batch = self.bob.get_pending_messages()

            self.assertEqual(batch, [expected])
            self.assertEqual(batch[0]["content"], content)

            self.assertTrue(history.append(batch[0]))

            self.bob.acknowledge_message(
                expected["message_id"],
            )

        self.assertEqual(
            self.bob.get_pending_messages(), [],
        )

        restored = HistoryStore(
            self.bob_id, self.path / "history",
        )

        self.assertEqual(
            restored.load_conversation(self.alice_id),
            [first, second],
        )


if __name__ == "__main__":
    unittest.main()
