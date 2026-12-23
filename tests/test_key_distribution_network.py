"""Test cryptographic identity distribution through TLS."""

import socket
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from client.key_store import KeyStore
from client.network import MessengerClient, RequestError
from client.trust_store import TrustStatus
from server.auth import AuthService
from server.client_registry import ClientRegistry
from server.contacts import ContactService
from server.database import Database
from server.generate_tls import generate_certificate
from server.login_limiter import LoginLimiter
from server.main import handle_client
from server.session_registry import SessionRegistry
from shared.tls import create_server_context


class KeyDistributionNetworkTests(unittest.TestCase):
    """Verify cryptographic identity operations through TLS."""

    def test_identity_lifecycle(self) -> None:
        """Verify registration, retrieval and identity persistence."""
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
                MessengerClient(
                    path / "server.crt",
                    path / f"client_{index}" / "keys",
                )
                for index in range(2)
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

                    alice_id = alice.signup(
                        "alice", "Alice",
                        "alice@example.com", password,
                    )

                    bob_id = bob.signup(
                        "bob", "Bob",
                        "bob@example.com", password,
                    )

                    with self.assertRaises(ConnectionError):
                        alice.initialize_identity(password)

                    with self.assertRaises(ConnectionError):
                        alice.get_public_keys(bob_id)

                    alice.login("alice", password)
                    bob.login("bob", password)

                    alice.initialize_identity(password)
                    bob.initialize_identity(password)

                    self.assertIsNotNone(alice.identity)
                    self.assertIsNotNone(bob.identity)

                    alice_keys = alice.identity.public_keys()
                    bob_keys = bob.identity.public_keys()

                    self.assertNotEqual(alice_keys, bob_keys)

                    with self.assertRaises(RequestError):
                        alice.get_public_keys(bob_id)

                    friendship_id = alice.add_contact(bob_id)

                    bob.respond_friend_request(
                        friendship_id, True,
                    )

                    self.assertEqual(
                        alice.get_public_keys(bob_id),
                        {"user_id": bob_id, **bob_keys},
                    )

                    self.assertEqual(
                        bob.get_public_keys(alice_id),
                        {"user_id": alice_id, **alice_keys},
                    )
                    self.assertEqual(
                        alice.get_contact_trust(bob_id),
                        TrustStatus.UNVERIFIED,
                    )

                    self.assertEqual(
                        alice.derive_contact_key(bob_id),
                        bob.derive_contact_key(alice_id),
                    )

                    self.assertTrue(
                        alice.verify_contact_identity(
                            bob_id,
                            bob.get_local_fingerprint(),
                        ),
                    )

                    self.assertEqual(
                        alice.get_contact_trust(bob_id),
                        TrustStatus.VERIFIED,
                    )
                    alice.logout()
                    self.assertIsNone(alice.identity)

                    alice.login("alice", password)
                    alice.initialize_identity(password)
                    self.assertEqual(
                        alice.get_contact_trust(bob_id),
                        TrustStatus.VERIFIED,
                    )
                    self.assertEqual(
                        alice.identity.public_keys(),
                        alice_keys,
                    )

                    other_store = KeyStore(
                        alice_id, path / "other_device",
                    )

                    other_identity = other_store.generate(
                        password.encode("utf-8"),
                    )

                    with self.assertRaises(RequestError):
                        alice.register_public_keys(other_identity)

                    self.assertEqual(
                        bob.get_public_keys(alice_id),
                        {"user_id": alice_id, **alice_keys},
                    )

                    alice.block_contact(bob_id)

                    with self.assertRaises(RequestError):
                        bob.get_public_keys(alice_id)

                    with self.assertRaises(RequestError):
                        alice.get_public_keys(bob_id)

                finally:
                    for client in clients:
                        client.disconnect()
                        self.assertIsNone(client.identity)

                    for worker in workers:
                        worker.join(timeout=5)

                self.assertEqual(registry.count(), 0)
                self.assertEqual(sessions.count(), 0)


if __name__ == "__main__":
    unittest.main()
