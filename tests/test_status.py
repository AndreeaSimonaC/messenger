"""Test authenticated presence updates and status validation."""

import socket
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from client.network import MessengerClient, RequestError
from server.auth import AuthService
from server.client_registry import ClientRegistry
from server.contacts import ContactService
from server.database import Database
from server.generate_tls import generate_certificate
from server.login_limiter import LoginLimiter
from server.main import handle_client
from server.session_registry import SessionRegistry
from shared.tls import create_server_context


class StatusTests(unittest.TestCase):
    """Verify thread-safe presence updates and session ownership."""

    def setUp(self) -> None:
        """Create an authenticated session for status testing."""
        self.sessions = SessionRegistry()

        self.user = {
            "user_id": "user-1",
            "username": "andreea",
            "display_name": "Andreea",
            "status": "Available",
        }

        self.assertTrue(
            self.sessions.register("client-1", self.user),
        )

    def test_valid_status_updates(self) -> None:
        """Verify that all supported presence states are accepted."""
        for status in (
            "Available", "Busy", "Away", "Invisible",
        ):
            with self.subTest(status=status):
                self.assertTrue(
                    self.sessions.update_status(
                        "user-1", "client-1", status,
                    ),
                )

                session = self.sessions.get("user-1")

                self.assertEqual(session["status"], status)

    def test_invalid_status(self) -> None:
        """Verify rejection of unsupported presence states."""
        for status in ("", "Offline", "Unknown"):
            with self.subTest(status=status):
                self.assertFalse(
                    self.sessions.update_status(
                        "user-1", "client-1", status,
                    ),
                )

        session = self.sessions.get("user-1")
        self.assertEqual(session["status"], "Available")

    def test_unauthorized_status_update(self) -> None:
        """Verify rejection of updates from another connection."""
        self.assertFalse(
            self.sessions.update_status(
                "user-1", "client-2", "Invisible",
            ),
        )

        session = self.sessions.get("user-1")

        self.assertEqual(session["status"], "Available")

    def test_unknown_session(self) -> None:
        """Verify rejection of updates to nonexistent sessions."""
        self.assertFalse(
            self.sessions.update_status(
                "unknown", "client-1", "Busy",
            ),
        )

    def test_update_after_logout(self) -> None:
        """Verify rejection of updates after session removal."""
        self.sessions.unregister("user-1", "client-1")

        self.assertFalse(
            self.sessions.update_status(
                "user-1", "client-1", "Away",
            ),
        )

        self.assertIsNone(self.sessions.get("user-1"))

    def test_profile_preservation(self) -> None:
        """Verify that updating presence preserves account details."""
        self.assertTrue(
            self.sessions.update_status(
                "user-1", "client-1", "Busy",
            ),
        )

        session = self.sessions.get("user-1")

        self.assertEqual(session["user_id"], "user-1")
        self.assertEqual(session["username"], "andreea")
        self.assertEqual(session["display_name"], "Andreea")
        self.assertEqual(session["client_id"], "client-1")
        self.assertEqual(session["status"], "Busy")
        self.assertEqual(self.sessions.count(), 1)


class StatusIntegrationTests(unittest.TestCase):
    """Verify authenticated presence changes over TLS connections."""

    def test_status_lifecycle(self) -> None:
        """Verify dynamic status changes between two contacts."""
        registry = ClientRegistry()
        sessions = SessionRegistry()
        limiter = LoginLimiter()
        workers: list[threading.Thread] = []

        with TemporaryDirectory() as directory, socket.socket() as listener:
            path = Path(directory)
            generate_certificate(path)

            database = Database(path / "test.db")
            auth = AuthService(database)
            contacts = ContactService(database, sessions)

            tls_context = create_server_context(
                path / "server.crt", path / "server.key",
            )

            sender = MessengerClient(path / "server.crt")
            receiver = MessengerClient(path / "server.crt")

            clients = [sender, receiver]

            listener.bind(("127.0.0.1", 0))
            listener.listen()
            listener.settimeout(5)
            port = listener.getsockname()[1]

            with ThreadPoolExecutor(max_workers=2) as pool:
                futures = [
                    pool.submit(client.connect, port=port)
                    for client in clients
                ]

                try:
                    for _ in clients:
                        connection, address = listener.accept()

                        worker = threading.Thread(
                            target=handle_client,
                            args=(
                                connection, address, registry,
                                auth, tls_context, sessions, limiter,
                                contacts,
                            ),
                            daemon=True,
                        )

                        workers.append(worker)
                        worker.start()

                    for future in futures:
                        future.result(timeout=5)

                    with self.assertRaisesRegex(
                        RequestError, "Not signed in",
                    ):
                        sender.set_status("Busy")

                    password = "Port2K_Test_Password_2000"

                    sender_id = sender.signup(
                        "andreea", "Andreea",
                        "andreea@example.com", password,
                    )

                    receiver_id = receiver.signup(
                        "alex2000", "Alex",
                        "alex@example.com", password,
                    )

                    sender.login("andreea", password)
                    receiver.login("alex2000", password)

                    friendship_id = sender.add_contact(receiver_id)

                    receiver.respond_friend_request(
                        friendship_id, True,
                    )

                    for status in (
                        "Busy", "Away", "Invisible", "Available",
                    ):
                        with self.subTest(status=status):
                            confirmed = sender.set_status(status)

                            self.assertEqual(confirmed, status)
                            self.assertEqual(
                                sender.user["status"], status,
                            )

                            session = sessions.get(sender_id)

                            self.assertEqual(
                                session["status"], status,
                            )

                            public_status = (
                                "Offline" if status == "Invisible"
                                else status
                            )

                            self.assertEqual(
                                receiver.get_friends()[0]["status"],
                                public_status,
                            )

                            self.assertTrue(sender.ping())

                    with self.assertRaisesRegex(
                        RequestError, "Invalid presence status",
                    ):
                        sender.set_status("Offline")

                    with self.assertRaises(RequestError):
                        sender.set_status("Unknown")

                    self.assertEqual(
                        sender.user["status"], "Available",
                    )

                    self.assertEqual(
                        receiver.get_friends()[0]["status"],
                        "Available",
                    )

                    self.assertEqual(
                        sender.get_friends()[0]["status"],
                        "Available",
                    )

                    sender.logout()

                    self.assertEqual(
                        receiver.get_friends()[0]["status"],
                        "Offline",
                    )

                    with self.assertRaisesRegex(
                        RequestError, "Not signed in",
                    ):
                        sender.set_status("Busy")

                    receiver.logout()

                finally:
                    for client in clients:
                        client.disconnect()

                    for worker in workers:
                        worker.join(timeout=5)

                self.assertEqual(registry.count(), 0)
                self.assertEqual(sessions.count(), 0)


if __name__ == "__main__":
    unittest.main()
