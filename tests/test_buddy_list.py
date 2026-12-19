"""Test accepted contact retrieval and buddy list authorization."""

import socket
import threading
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from client.network import MessengerClient, RequestError
from server.auth import AuthenticationError, AuthService
from server.client_registry import ClientRegistry
from server.contacts import ContactService
from server.database import Database
from server.generate_tls import generate_certificate
from server.login_limiter import LoginLimiter
from server.main import _process_contact_request, handle_client
from server.session_registry import SessionRegistry
from shared.tls import create_server_context


class BuddyListTests(unittest.TestCase):
    """Verify accepted contact retrieval and account isolation."""

    def setUp(self) -> None:
        """Create accounts with different friendship states."""
        self.directory = TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)

        self.database = Database(
            Path(self.directory.name) / "test.db",
        )

        self.contacts = ContactService(self.database)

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

        self.ana_id = self.database.create_user(
            "ana", "Ana",
            "ana@example.com", "test_hash",
        )

        self.friendship_id = self.contacts.send_friend_request(
            self.andreea_id, self.alex_id,
        )

        self.contacts.respond_to_request(
            self.alex_id, self.friendship_id, True,
        )

        self.contacts.send_friend_request(
            self.andreea_id, self.maria_id,
        )

        declined_id = self.contacts.send_friend_request(
            self.andreea_id, self.ana_id,
        )

        self.contacts.respond_to_request(
            self.ana_id, declined_id, False,
        )

    def test_reciprocal_friendship(self) -> None:
        """Verify that accepted contacts appear in both lists."""
        andreea_friends = self.contacts.get_friends(
            self.andreea_id,
        )

        alex_friends = self.contacts.get_friends(self.alex_id)

        self.assertEqual(len(andreea_friends), 1)
        self.assertEqual(len(alex_friends), 1)

        self.assertEqual(
            andreea_friends[0]["user_id"], self.alex_id,
        )

        self.assertEqual(
            alex_friends[0]["user_id"], self.andreea_id,
        )

        self.assertEqual(
            andreea_friends[0]["friendship_id"],
            alex_friends[0]["friendship_id"],
        )

    def test_exclude_unaccepted_contacts(self) -> None:
        """Verify exclusion of pending and declined contacts."""
        friends = self.contacts.get_friends(self.andreea_id)
        friend_ids = [friend["user_id"] for friend in friends]

        self.assertNotIn(self.maria_id, friend_ids)
        self.assertNotIn(self.ana_id, friend_ids)

        self.assertEqual(
            self.contacts.get_friends(self.maria_id), [],
        )

        self.assertEqual(
            self.contacts.get_friends(self.ana_id), [],
        )

    def test_public_friend_profile(self) -> None:
        """Verify that friend profiles contain public data only."""
        friend = self.contacts.get_friends(self.andreea_id)[0]

        self.assertEqual(friend["username"], "alex2000")
        self.assertEqual(friend["display_name"], "Alex")
        self.assertEqual(friend["friendship_id"], self.friendship_id)

        self.assertEqual(
            set(friend),
            {
                "friendship_id", "user_id",
                "username", "display_name",
            },
        )

    def test_session_identity(self) -> None:
        """Verify that friend lists use the authenticated account."""
        response = _process_contact_request(
            {
                "type": "get_friends",
                "user_id": self.andreea_id,
            },
            self.contacts,
            {"user_id": self.maria_id},
        )

        self.assertEqual(response["type"], "friends_success")
        self.assertEqual(response["friends"], [])

    def test_authentication_required(self) -> None:
        """Verify that unauthenticated contact access is rejected."""
        with self.assertRaises(AuthenticationError):
            _process_contact_request(
                {"type": "get_friends"},
                self.contacts,
                {},
            )


class BuddyListIntegrationTests(unittest.TestCase):
    """Verify contact retrieval over a secure connection."""

    def test_friend_list_lifecycle(self) -> None:
        """Verify reciprocal contact retrieval after acceptance."""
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
                    client.get_friends()

                password = "Port2K_Test_Password_2000"

                andreea_id = client.signup(
                    "andreea", "Andreea",
                    "andreea@example.com", password,
                )

                alex_id = client.signup(
                    "alex2000", "Alex",
                    "alex@example.com", password,
                )

                client.login("andreea", password)

                self.assertEqual(client.get_friends(), [])

                friendship_id = client.add_contact(alex_id)

                self.assertEqual(client.get_friends(), [])

                client.logout()
                client.login("alex2000", password)

                self.assertEqual(client.get_friends(), [])

                client.respond_friend_request(
                    friendship_id, True,
                )

                friends = client.get_friends()

                self.assertEqual(len(friends), 1)
                self.assertEqual(
                    friends[0]["user_id"], andreea_id,
                )

                client.logout()
                client.login("andreea", password)

                friends = client.get_friends()

                self.assertEqual(len(friends), 1)
                self.assertEqual(friends[0]["user_id"], alex_id)
                self.assertEqual(
                    friends[0]["friendship_id"], friendship_id,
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
