"""Test profile updates through the Port2K TLS protocol."""

import socket
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image

from client.network import MessengerClient, RequestError
from server.auth import AuthService
from server.client_registry import ClientRegistry
from server.contacts import ContactService
from server.database import Database
from server.generate_tls import generate_certificate
from server.login_limiter import LoginLimiter
from server.main import handle_client
from server.session_registry import SessionRegistry
from shared.avatar import prepare_avatar
from shared.tls import create_server_context


class ProfileNetworkTests(unittest.TestCase):
    """Verify profile synchronization between authenticated clients."""

    def test_profile_lifecycle(self) -> None:
        """Verify profile updates, visibility and persistence."""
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
                        alice.update_profile("Unauthorized", "")

                    alice_id = alice.signup(
                        "alice", "Alice",
                        "alice@example.com", password,
                    )

                    bob_id = bob.signup(
                        "bob", "Bob",
                        "bob@example.com", password,
                    )

                    alice.login("alice", password)
                    bob.login("bob", password)

                    friendship_id = alice.add_contact(bob_id)

                    bob.respond_friend_request(
                        friendship_id, True,
                    )

                    image_path = path / "avatar.png"

                    with Image.new(
                        "RGB", (200, 200), "blue",
                    ) as image:
                        image.save(image_path)

                    avatar = prepare_avatar(image_path)

                    alice.set_status_message("Back to 2006!")
                    alice.set_status("Busy")

                    profile = alice.update_profile(
                        "Alice 2000", avatar,
                    )

                    self.assertEqual(profile["user_id"], alice_id)
                    self.assertEqual(profile["username"], "alice")
                    self.assertEqual(
                        profile["display_name"], "Alice 2000",
                    )
                    self.assertEqual(profile["avatar"], avatar)
                    self.assertEqual(profile["status"], "Busy")
                    self.assertEqual(
                        profile["status_message"], "Back to 2006!",
                    )

                    session = sessions.get(alice_id)

                    self.assertIsNotNone(session)
                    self.assertEqual(
                        session["display_name"], "Alice 2000",
                    )

                    friends = bob.get_friends()

                    self.assertEqual(
                        friends[0]["display_name"], "Alice 2000",
                    )
                    self.assertEqual(friends[0]["avatar"], avatar)

                    with self.assertRaises(RequestError):
                        alice.update_profile("Invalid", "invalid!!")

                    alice.logout()

                    friends = bob.get_friends()

                    self.assertEqual(friends[0]["status"], "Offline")
                    self.assertEqual(friends[0]["avatar"], avatar)

                    profile = alice.login("alice", password)

                    self.assertEqual(
                        profile["display_name"], "Alice 2000",
                    )
                    self.assertEqual(profile["avatar"], avatar)

                    alice.update_profile("Alice 2000", "")

                    friends = bob.get_friends()

                    self.assertEqual(friends[0]["avatar"], "")

                finally:
                    for client in clients:
                        client.disconnect()

                    for worker in workers:
                        worker.join(timeout=5)

                self.assertEqual(registry.count(), 0)
                self.assertEqual(sessions.count(), 0)


if __name__ == "__main__":
    unittest.main()
