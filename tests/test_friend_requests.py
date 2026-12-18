"""Test incoming friendship requests and recipient responses."""

import socket
import threading
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from client.network import MessengerClient, RequestError
from server.auth import AuthService
from server.client_registry import ClientRegistry
from server.contacts import ContactError, ContactService
from server.database import Database
from server.generate_tls import generate_certificate
from server.login_limiter import LoginLimiter
from server.main import _process_contact_request, handle_client
from server.session_registry import SessionRegistry
from shared.tls import create_server_context


class FriendRequestTests(unittest.TestCase):
    """Verify incoming requests and recipient authorization."""

    def setUp(self) -> None:
        """Create accounts and a pending friendship request."""
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)

        self.database = Database(
            Path(self.directory.name) / "test.db",
        )

        self.contacts = ContactService(self.database)

        self.sender_id = self.database.create_user(
            "alex2000", "Alex",
            "alex@example.com", "test_hash",
        )

        self.receiver_id = self.database.create_user(
            "andreea", "Andreea",
            "andreea@example.com", "test_hash",
        )

        self.other_id = self.database.create_user(
            "maria", "Maria",
            "maria@example.com", "test_hash",
        )

        self.friendship_id = self.contacts.send_friend_request(
            self.sender_id, self.receiver_id,
        )

    def test_incoming_requests(self) -> None:
        """Verify that only the recipient receives the request."""
        requests = self.contacts.get_pending_requests(
            self.receiver_id,
        )

        self.assertEqual(len(requests), 1)
        self.assertEqual(
            requests[0]["friendship_id"], self.friendship_id,
        )
        self.assertEqual(requests[0]["sender_id"], self.sender_id)
        self.assertEqual(requests[0]["username"], "alex2000")
        self.assertEqual(requests[0]["display_name"], "Alex")

        self.assertEqual(
            self.contacts.get_pending_requests(self.sender_id), [],
        )

        self.assertEqual(
            self.contacts.get_pending_requests(self.other_id), [],
        )

    def test_public_sender_profile(self) -> None:
        """Verify that incoming requests contain public data only."""
        request = self.contacts.get_pending_requests(
            self.receiver_id,
        )[0]

        self.assertNotIn("email", request)
        self.assertNotIn("password_hash", request)

    def test_accept_request(self) -> None:
        """Verify that accepting a request creates a friendship."""
        self.contacts.respond_to_request(
            self.receiver_id, self.friendship_id, True,
        )

        friendship = self.database.get_friendship(
            self.friendship_id,
        )

        self.assertEqual(friendship["status"], "accepted")

        sender_friends = self.database.get_friends(self.sender_id)
        receiver_friends = self.database.get_friends(self.receiver_id)

        self.assertEqual(len(sender_friends), 1)
        self.assertEqual(len(receiver_friends), 1)

        self.assertEqual(
            sender_friends[0]["user_id"], self.receiver_id,
        )
        self.assertEqual(
            receiver_friends[0]["user_id"], self.sender_id,
        )

        self.assertEqual(
            self.contacts.get_pending_requests(self.receiver_id), [],
        )

    def test_decline_request(self) -> None:
        """Verify that declining a request creates no friendship."""
        self.contacts.respond_to_request(
            self.receiver_id, self.friendship_id, False,
        )

        friendship = self.database.get_friendship(
            self.friendship_id,
        )

        self.assertEqual(friendship["status"], "declined")

        self.assertEqual(
            self.database.get_friends(self.sender_id), [],
        )

        self.assertEqual(
            self.database.get_friends(self.receiver_id), [],
        )

        self.assertEqual(
            self.contacts.get_pending_requests(self.receiver_id), [],
        )

    def test_unauthorized_response(self) -> None:
        """Verify that only the recipient can answer the request."""
        for user_id in (self.sender_id, self.other_id):
            with self.assertRaises(ContactError):
                self.contacts.respond_to_request(
                    user_id, self.friendship_id, True,
                )

        friendship = self.database.get_friendship(
            self.friendship_id,
        )

        self.assertEqual(friendship["status"], "pending")

    def test_repeated_response(self) -> None:
        """Verify that an answered request cannot be modified."""
        self.contacts.respond_to_request(
            self.receiver_id, self.friendship_id, True,
        )

        with self.assertRaises(ContactError):
            self.contacts.respond_to_request(
                self.receiver_id, self.friendship_id, False,
            )

    def test_invalid_identifier(self) -> None:
        """Verify rejection of a malformed friendship identifier."""
        with self.assertRaises(ContactError):
            self.contacts.respond_to_request(
                self.receiver_id, "invalid", True,
            )

    def test_invalid_response(self) -> None:
        """Verify rejection of a non-boolean friendship response."""
        with self.assertRaises(ContactError):
            _process_contact_request(
                {
                    "type": "respond_friend_request",
                    "friendship_id": self.friendship_id,
                    "accepted": "yes",
                },
                self.contacts,
                {"user_id": self.receiver_id},
            )


class FriendRequestIntegrationTests(unittest.TestCase):
    """Verify friendship operations over a TLS connection."""

    def test_friendship_lifecycle(self) -> None:
        """Verify sending, retrieving and accepting a request."""
        registry = ClientRegistry()
        sessions = SessionRegistry()
        limiter = LoginLimiter()

        with TemporaryDirectory() as directory, socket.socket() as listener:
            path = Path(directory)
            generate_certificate(path)

            database = Database(path / "test.db")
            auth = AuthService(database)
            contacts = ContactService(database)

            tls_context = create_server_context(
                path / "server.crt", path / "server.key",
            )

            listener.bind(("127.0.0.1", 0))
            listener.listen()
            listener.settimeout(5)
            port = listener.getsockname()[1]

            client = MessengerClient(path / "server.crt")

            def serve_client() -> None:
                """Accept and handle the test client connection."""
                connection, address = listener.accept()

                handle_client(
                    connection, address, registry, auth,
                    tls_context, sessions, limiter, contacts,
                )

            worker = threading.Thread(
                target=serve_client, daemon=True,
            )
            worker.start()

            try:
                client.connect(port=port)

                with self.assertRaisesRegex(
                    RequestError, "Not signed in",
                ):
                    client.get_friend_requests()

                password = "Port2K_Test_Password_2000"

                sender_id = client.signup(
                    "alex2000", "Alex",
                    "alex@example.com", password,
                )

                receiver_id = client.signup(
                    "andreea", "Andreea",
                    "andreea@example.com", password,
                )

                client.login("alex2000", password)

                friendship_id = client.add_contact(receiver_id)

                self.assertEqual(client.get_friend_requests(), [])

                with self.assertRaises(RequestError):
                    client.respond_friend_request(
                        friendship_id, True,
                    )

                client.logout()

                with self.assertRaisesRegex(
                    RequestError, "Not signed in",
                ):
                    client.respond_friend_request(
                        friendship_id, True,
                    )

                client.login("andreea", password)

                requests = client.get_friend_requests()

                self.assertEqual(len(requests), 1)
                self.assertEqual(
                    requests[0]["friendship_id"], friendship_id,
                )
                self.assertEqual(requests[0]["sender_id"], sender_id)

                client.respond_friend_request(friendship_id, True)

                self.assertEqual(client.get_friend_requests(), [])

                contact = client.search_user("alex2000")
                self.assertEqual(contact["relationship"], "accepted")

                with self.assertRaises(RequestError):
                    client.respond_friend_request(
                        friendship_id, False,
                    )

                self.assertTrue(client.ping())

                client.logout()

            finally:
                client.disconnect()
                worker.join(timeout=5)

            self.assertFalse(worker.is_alive())
            self.assertEqual(registry.count(), 0)
            self.assertEqual(sessions.count(), 0)


if __name__ == "__main__":
    unittest.main()
