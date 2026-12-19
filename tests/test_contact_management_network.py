"""Test contact management operations through the TLS protocol."""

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


class ContactManagementNetworkTests(unittest.TestCase):
    """Verify contact management between connected clients."""

    def test_contact_management_lifecycle(self) -> None:
        """Verify removal, blocking and unblocking through TLS."""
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

            clients = [
                MessengerClient(path / "server.crt")
                for _ in range(2)
            ]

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
                                auth, tls_context, sessions,
                                limiter, contacts,
                            ),
                            daemon=True,
                        )

                        workers.append(worker)
                        worker.start()

                    for future in futures:
                        future.result(timeout=5)

                    alice, bob = clients
                    password = "Port2K_Test_Password_2000!"

                    with self.assertRaises(RequestError):
                        alice.get_blocked_contacts()

                    alice_id = alice.signup(
                        "alice", "Alice",
                        "alice@example.com", password,
                    )

                    bob_id = bob.signup(
                        "bob", "Bob",
                        "bob@example.com", password,
                    )

                    with self.assertRaises(RequestError):
                        alice.block_contact(bob_id)

                    with self.assertRaises(RequestError):
                        alice.remove_contact(bob_id)

                    with self.assertRaises(RequestError):
                        alice.unblock_contact(bob_id)

                    alice.login("alice", password)
                    bob.login("bob", password)

                    friendship_id = alice.add_contact(bob_id)

                    bob.respond_friend_request(
                        friendship_id, True,
                    )

                    self.assertEqual(len(alice.get_friends()), 1)
                    self.assertEqual(len(bob.get_friends()), 1)

                    alice.remove_contact(bob_id)

                    self.assertEqual(alice.get_friends(), [])
                    self.assertEqual(bob.get_friends(), [])

                    friendship_id = bob.add_contact(alice_id)

                    alice.respond_friend_request(
                        friendship_id, True,
                    )

                    alice.block_contact(bob_id)

                    self.assertEqual(alice.get_friends(), [])
                    self.assertEqual(bob.get_friends(), [])

                    blocked = alice.get_blocked_contacts()

                    self.assertEqual(len(blocked), 1)
                    self.assertEqual(blocked[0]["user_id"], bob_id)
                    self.assertEqual(bob.get_blocked_contacts(), [])

                    with self.assertRaises(RequestError):
                        bob.search_user("alice")

                    with self.assertRaises(RequestError):
                        bob.add_contact(alice_id)

                    with self.assertRaises(RequestError):
                        alice.add_contact(bob_id)

                    with self.assertRaises(RequestError):
                        bob.unblock_contact(alice_id)

                    alice.logout()
                    alice.login("alice", password)

                    self.assertEqual(
                        len(alice.get_blocked_contacts()), 1,
                    )

                    alice.unblock_contact(bob_id)

                    self.assertEqual(
                        alice.get_blocked_contacts(), [],
                    )

                    self.assertEqual(alice.get_friends(), [])
                    self.assertEqual(bob.get_friends(), [])

                    friendship_id = bob.add_contact(alice_id)

                    alice.respond_friend_request(
                        friendship_id, True,
                    )

                    self.assertEqual(len(alice.get_friends()), 1)
                    self.assertEqual(len(bob.get_friends()), 1)

                finally:
                    for client in clients:
                        client.disconnect()

                    for worker in workers:
                        worker.join(timeout=5)

                self.assertEqual(registry.count(), 0)
                self.assertEqual(sessions.count(), 0)


if __name__ == "__main__":
    unittest.main()
