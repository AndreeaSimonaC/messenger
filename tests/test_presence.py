"""Test contact presence and invisible session privacy."""

import socket
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from client.network import MessengerClient
from server.auth import AuthService
from server.client_registry import ClientRegistry
from server.contacts import ContactService
from server.database import Database
from server.generate_tls import generate_certificate
from server.login_limiter import LoginLimiter
from server.main import handle_client
from server.session_registry import SessionRegistry
from shared.tls import create_server_context


class PresenceTests(unittest.TestCase):
    """Verify public presence and invisible account protection."""

    def setUp(self) -> None:
        """Create accounts, accepted contacts and a session registry."""
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)

        self.database = Database(
            Path(self.directory.name) / "test.db",
        )

        self.sessions = SessionRegistry()
        self.contacts = ContactService(
            self.database, self.sessions,
        )

        self.andreea_id = self.database.create_user(
            "andreea", "Andreea",
            "andreea@example.com", "test_hash",
        )

        self.alex_id = self.database.create_user(
            "alex2000", "Alex",
            "alex@example.com", "test_hash",
        )

        self.maria_id = self.database.create_user(
            "maria", "Maria",
            "maria@example.com", "test_hash",
        )

        friendship_id = self.contacts.send_friend_request(
            self.andreea_id, self.alex_id,
        )

        self.contacts.respond_to_request(
            self.alex_id, friendship_id, True,
        )

    def _register_alex(self, status: str) -> None:
        """Register an active session for the test contact.

        Args:
            status: Initial presence status of the contact.
        """
        user = {
            "user_id": self.alex_id,
            "username": "alex2000",
            "display_name": "Alex",
            "status": status,
        }

        self.assertTrue(
            self.sessions.register("client-alex", user),
        )

    def _friend_status(self) -> str:
        """Retrieve the public status of the accepted contact.

        Returns:
            Status visible to the authenticated friend.
        """
        friends = self.contacts.get_friends_with_presence(
            self.andreea_id,
        )

        self.assertEqual(len(friends), 1)

        return friends[0]["status"]

    def test_offline_contact(self) -> None:
        """Verify that a disconnected friend appears offline."""
        self.assertEqual(self._friend_status(), "Offline")

    def test_available_contact(self) -> None:
        """Verify that an available friend appears online."""
        self._register_alex("Available")

        self.assertEqual(self._friend_status(), "Available")

    def test_busy_contact(self) -> None:
        """Verify that busy presence remains visible."""
        self._register_alex("Busy")

        self.assertEqual(self._friend_status(), "Busy")

    def test_away_contact(self) -> None:
        """Verify that away presence remains visible."""
        self._register_alex("Away")

        self.assertEqual(self._friend_status(), "Away")

    def test_invisible_contact(self) -> None:
        """Verify that invisible sessions appear offline."""
        self._register_alex("Invisible")

        self.assertEqual(self._friend_status(), "Offline")
        self.assertIsNotNone(self.sessions.get(self.alex_id))

    def test_logout_updates_presence(self) -> None:
        """Verify that removing a session updates presence."""
        self._register_alex("Available")

        self.assertEqual(self._friend_status(), "Available")

        self.sessions.unregister(self.alex_id, "client-alex")

        self.assertEqual(self._friend_status(), "Offline")

    def test_non_friend_exclusion(self) -> None:
        """Verify that unrelated online accounts are excluded."""
        self.assertTrue(
            self.sessions.register("client-maria", {
                "user_id": self.maria_id,
                "username": "maria",
                "display_name": "Maria",
                "status": "Available",
            }),
        )

        friends = self.contacts.get_friends_with_presence(
            self.andreea_id,
        )

        self.assertEqual(len(friends), 1)
        self.assertEqual(friends[0]["user_id"], self.alex_id)

    def test_private_session_data(self) -> None:
        """Verify that public presence exposes no connection data."""
        self._register_alex("Available")

        friend = self.contacts.get_friends_with_presence(
            self.andreea_id,
        )[0]

        self.assertEqual(
            set(friend),
            {
                "friendship_id", "user_id",
                "username", "display_name", "status",
                "status_message", "avatar",
            },
        )

        self.assertNotIn("client_id", friend)
        self.assertNotIn("email", friend)
        self.assertNotIn("password_hash", friend)


class PresenceIntegrationTests(unittest.TestCase):
    """Verify presence updates between connected TLS clients."""

    def test_presence_lifecycle(self) -> None:
        """Verify online, offline and invisible account states."""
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

                    password = "Port2K_Test_Password_2000"

                    sender.signup(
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

                    self.assertEqual(
                        sender.get_friends()[0]["status"],
                        "Available",
                    )

                    self.assertEqual(
                        receiver.get_friends()[0]["status"],
                        "Available",
                    )

                    receiver.logout()

                    self.assertEqual(
                        sender.get_friends()[0]["status"],
                        "Offline",
                    )

                    profile = receiver.login(
                        "alex2000", password, invisible=True,
                    )

                    self.assertEqual(profile["status"], "Invisible")

                    self.assertEqual(
                        sender.get_friends()[0]["status"],
                        "Offline",
                    )

                    self.assertTrue(receiver.ping())

                    self.assertEqual(
                        receiver.get_friends()[0]["status"],
                        "Available",
                    )

                    receiver.logout()
                    receiver.login("alex2000", password)

                    self.assertEqual(
                        sender.get_friends()[0]["status"],
                        "Available",
                    )

                    sender.logout()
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
