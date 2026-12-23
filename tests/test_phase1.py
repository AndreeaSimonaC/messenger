"""Test message framing, concurrent connections and client cleanup."""

import json
import socket
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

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
from shared.encrypted_message import validate_encrypted_message
from shared.protocol import receive_message, send_message
from shared.tls import create_client_context, create_server_context


class PhaseOneTests(unittest.TestCase):
    """Verify Phase 1 networking using local sockets."""

    def test_protocol(self) -> None:
        """Verify serialization and consecutive message reception."""
        a, b = socket.socketpair()

        with a, b:
            b.settimeout(2)

            send_message(a, {"type": "ping"})
            send_message(a, {"text": "Bună!"})

            self.assertEqual(receive_message(b), {"type": "ping"})
            self.assertEqual(receive_message(b), {"text": "Bună!"})

    def test_fragmented_frame(self) -> None:
        """Verify reconstruction of fragmented messages."""
        a, b = socket.socketpair()

        with a, b:
            b.settimeout(2)
            payload = b'{"type":"ping"}'
            frame = len(payload).to_bytes(4, "big") + payload

            def send_fragments() -> None:
                """Send the frame one byte at a time."""
                for byte in frame:
                    a.sendall(bytes([byte]))

            worker = threading.Thread(target=send_fragments)
            worker.start()

            self.assertEqual(receive_message(b), {"type": "ping"})
            worker.join()

    def test_multiple_clients(self) -> None:
        """Verify concurrent TLS connections, sessions and cleanup."""
        registry = ClientRegistry()
        sessions = SessionRegistry()
        limiter = LoginLimiter()
        workers: list[threading.Thread] = []

        with TemporaryDirectory() as directory, socket.socket() as listener:
            path = Path(directory)
            generate_certificate(path)

            database = Database(path / "test.db")
            auth = AuthService(database)
            contacts = ContactService(database)

            tls_context = create_server_context(
                path / "server.crt", path / "server.key",
            )
            clients = [
                MessengerClient(
                    path / "server.crt",
                    path / f"client_{index}" / "keys",
                )
                for index in range(3)
            ]

            listener.bind(("127.0.0.1", 0))
            listener.listen()
            listener.settimeout(5)
            port = listener.getsockname()[1]

            with ThreadPoolExecutor(max_workers=3) as pool:
                futures = [pool.submit(client.connect, port=port)
                           for client in clients]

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

                    ids = [future.result(timeout=5) for future in futures]

                    self.assertEqual(len(set(ids)), 3)
                    self.assertEqual(registry.count(), 3)
                    self.assertTrue(all(c.ping() for c in clients))

                    event_data = {"text": "TLS event"}

                    self.assertTrue(registry.queue_event(
                        ids[0], "test_event", event_data,
                    ))

                    events = []

                    for _ in range(100):
                        events = clients[0].poll_events()

                        if events:
                            break

                        threading.Event().wait(0.02)

                    self.assertEqual(events, [{
                        "type": "event",
                        "event": "test_event",
                        "data": event_data,
                    }])

                    self.assertEqual(clients[1].poll_events(), [])
                    self.assertTrue(clients[0].ping())

                    password = "Port2K_Test_Password_2000"

                    user_id = clients[0].signup(
                        "andreea", "Andreea",
                        "andreea@example.com", password,
                    )

                    friend_id = clients[1].signup(
                        "alex2000", "Alex",
                        "alex@example.com", password,
                    )

                    with self.assertRaises(RequestError):
                        clients[0].login("andreea", "wrong_password")

                    with self.assertRaisesRegex(
                        RequestError, "Not signed in",
                    ):
                        clients[0].search_user("alex2000")

                    with self.assertRaisesRegex(
                        RequestError, "Not signed in",
                    ):
                        clients[0].add_contact(friend_id)

                    with self.assertRaisesRegex(
                        RequestError, "Not signed in",
                    ):
                        clients[0].send_message(friend_id, "Hello")

                    user = clients[0].login("andreea", password)
                    clients[0].initialize_identity(password)
                    self.assertEqual(user["user_id"], user_id)
                    self.assertEqual(user["status"], "Available")
                    self.assertNotIn("password_hash", user)
                    self.assertEqual(sessions.count(), 1)

                    contact = clients[0].search_user("ALEX2000")

                    self.assertEqual(contact["user_id"], friend_id)
                    self.assertEqual(contact["relationship"], "none")

                    friendship_id = clients[0].add_contact(friend_id)

                    friendship = database.get_friendship(friendship_id)

                    self.assertIsNotNone(friendship)
                    self.assertEqual(friendship["status"], "pending")

                    contact = clients[0].search_user("alex2000")
                    self.assertEqual(contact["relationship"], "pending")

                    with self.assertRaises(RequestError):
                        clients[0].add_contact(friend_id)

                    self.assertTrue(clients[0].ping())

                    with self.assertRaises(RequestError):
                        clients[1].login("andreea", password)

                    self.assertEqual(sessions.count(), 1)
                    self.assertIsNone(clients[1].user)

                    clients[1].login("alex2000", password)
                    clients[1].initialize_identity(password)
                    with self.assertRaisesRegex(
                        RequestError, "Contact unavailable",
                    ):
                        clients[0].send_message(friend_id, "Hello")

                    clients[1].respond_friend_request(
                        friendship_id, True,
                    )

                    with self.assertRaisesRegex(
                        RequestError, "Unexpected message fields",
                    ):
                        clients[0]._request({
                            "type": "send_message",
                            "recipient_id": friend_id,
                            "sender_id": friend_id,
                            "content": "Fake sender",
                        }, "message_success")

                    with self.assertRaisesRegex(
                        RequestError, "Invalid recipient ID",
                    ):
                        clients[0].send_message("invalid", "Hello")

                    sent = clients[0].send_message(
                        friend_id, "Welcome back, stranger!",
                    )

                    self.assertEqual(sent["sender_id"], user_id)
                    self.assertEqual(sent["recipient_id"], friend_id)

                    self.assertEqual(
                        sent["content"], "Welcome back, stranger!",
                    )

                    stored = database.get_pending_messages(
                        friend_id,
                    )

                    self.assertEqual(len(stored), 1)
                    self.assertEqual(
                        validate_encrypted_message(stored[0]),
                        stored[0],
                    )

                    self.assertNotEqual(
                        stored[0]["content"],
                        sent["content"],
                    )

                    self.assertEqual(
                        stored[0]["message_id"],
                        sent["message_id"],
                    )

                    with self.assertRaisesRegex(
                        RequestError, "Invalid encrypted content",
                    ):
                        clients[0]._request({
                            "type": "send_message",
                            "message_id": sent["message_id"],
                            "recipient_id": friend_id,
                            "timestamp": sent["timestamp"],
                            "content": "Unencrypted message",
                        }, "message_success")

                    events = []

                    for _ in range(100):
                        events = clients[1].poll_events()

                        if events:
                            break

                        threading.Event().wait(0.02)

                    self.assertEqual(events, [{
                        "type": "event",
                        "event": "message_received",
                        "data": sent,
                    }])
                    alice_history = HistoryStore(
                        user_id, path / "history",
                    )

                    bob_history = HistoryStore(
                        friend_id, path / "history",
                    )

                    self.assertTrue(
                        alice_history.append(sent),
                    )

                    self.assertTrue(
                        bob_history.append(events[0]["data"]),
                    )

                    self.assertNotEqual(
                        alice_history.path,
                        bob_history.path,
                    )

                    self.assertEqual(clients[2].poll_events(), [])

                    with self.assertRaisesRegex(
                        RequestError, "Message cannot be empty",
                    ):
                        clients[0].send_message(friend_id, "   ")

                    with self.assertRaisesRegex(
                        RequestError, "Message is too long",
                    ):
                        clients[0].send_message(friend_id, "a" * 4001)

                    with self.assertRaisesRegex(
                        RequestError, "You cannot message yourself",
                    ):
                        clients[0].send_message(user_id, "Hello")

                    self.assertEqual(
                        clients[1].get_pending_messages(), [sent],
                    )

                    clients[0].acknowledge_message(sent["message_id"])

                    self.assertEqual(
                        clients[1].get_pending_messages(), [sent],
                    )

                    clients[1].acknowledge_message(sent["message_id"])
                    self.assertEqual(
                        clients[1].get_pending_messages(), [],
                    )

                    clients[1].logout()

                    offline_message = clients[0].send_message(
                        friend_id, "Hello while offline!",
                    )

                    stored_offline = database.get_pending_messages(
                        friend_id,
                    )

                    self.assertEqual(len(stored_offline), 1)

                    self.assertEqual(
                        validate_encrypted_message(
                            stored_offline[0],
                        ),
                        stored_offline[0],
                    )

                    self.assertNotEqual(
                        stored_offline[0]["content"],
                        offline_message["content"],
                    )

                    clients[1].login("alex2000", password)
                    clients[1].initialize_identity(password)

                    received = clients[1].get_pending_messages()

                    self.assertEqual(
                        received,
                        [offline_message],
                    )

                    self.assertTrue(
                        alice_history.append(offline_message),
                    )

                    self.assertTrue(
                        bob_history.append(received[0]),
                    )

                    for history in (
                        alice_history, bob_history,
                    ):
                        records = [
                            json.loads(line)
                            for line in history.path.read_text(
                                encoding="utf-8",
                            ).splitlines()
                        ]

                        self.assertEqual(
                            records,
                            [sent, offline_message],
                        )

                    restored_history = HistoryStore(
                        friend_id, path / "history",
                    )

                    self.assertFalse(
                        restored_history.append(sent),
                    )

                    self.assertFalse(
                        restored_history.append(offline_message),
                    )
                    clients[1].acknowledge_message(
                        offline_message["message_id"],
                    )

                    self.assertEqual(
                        clients[1].get_pending_messages(), [],
                    )

                    clients[1].block_contact(user_id)

                    with self.assertRaisesRegex(
                        RequestError, "Contact unavailable",
                    ):
                        clients[0].send_message(friend_id, "Hello")

                    clients[1].unblock_contact(user_id)
                    clients[1].logout()

                    clients[0].logout()
                    self.assertIsNone(clients[0].user)
                    self.assertTrue(clients[0].ping())
                    self.assertEqual(sessions.count(), 0)

                    user = clients[1].login(
                        "andreea", password, invisible=True,
                    )

                    self.assertEqual(user["user_id"], user_id)
                    self.assertEqual(user["status"], "Invisible")

                    clients[1].logout()
                    self.assertIsNone(clients[1].user)
                    self.assertEqual(sessions.count(), 0)

                    for _ in range(5):
                        with self.assertRaisesRegex(
                            RequestError, "Invalid username or password",
                        ):
                            clients[2].login("unknown", "wrong_password")

                    with self.assertRaisesRegex(
                        RequestError, "Too many login attempts",
                    ):
                        clients[1].login("UNKNOWN", "wrong_password")

                    clients[2].login("andreea", password)
                    self.assertEqual(sessions.count(), 1)

                    clients[0].disconnect()
                    self.assertTrue(clients[1].ping())

                finally:
                    for client in clients:
                        client.disconnect()
                    for worker in workers:
                        worker.join(timeout=5)

                self.assertEqual(registry.count(), 0)
                self.assertEqual(sessions.count(), 0)

    def test_event_queue(self) -> None:
        """Verify event ordering, isolation and connection cleanup."""
        registry = ClientRegistry()
        a, b = socket.socketpair()

        with a, b:
            first = registry.register(a)
            second = registry.register(b)

            self.assertTrue(
                registry.queue_event(first, "test", {"value": 1})
            )
            self.assertTrue(
                registry.queue_event(first, "test", {"value": 2})
            )

            self.assertIsNone(registry.next_event(second))

            for value in (1, 2):
                self.assertEqual(registry.next_event(first), {
                    "type": "event",
                    "event": "test",
                    "data": {"value": value},
                })

            self.assertIsNone(registry.next_event(first))

            for _ in range(64):
                self.assertTrue(
                    registry.queue_event(first, "test", {})
                )

            self.assertFalse(
                registry.queue_event(first, "overflow", {})
            )

            registry.unregister(first)
            registry.unregister(second)

            self.assertIsNone(registry.next_event(first))
            self.assertFalse(
                registry.queue_event(first, "test", {})
            )
            self.assertEqual(registry.count(), 0)

    def test_event_before_response(self) -> None:
        """Verify event handling before a matching response."""
        client = MessengerClient()
        a, b = socket.socketpair()

        with a, b, ThreadPoolExecutor(max_workers=1) as pool:
            a.settimeout(2)
            b.settimeout(2)
            client._socket = a

            future = pool.submit(client.ping)
            request = receive_message(b)

            event = {
                "type": "event",
                "event": "test_message",
                "data": {"text": "Hello!"},
            }

            send_message(b, event)

            send_message(b, {
                "type": "pong",
                "request_id": request["request_id"],
            })

            self.assertTrue(future.result(timeout=5))
            self.assertEqual(client.poll_events(), [event])
            self.assertEqual(client.poll_events(), [])

            client._close()

    def test_poll_events(self) -> None:
        """Verify event reception without an active request."""
        client = MessengerClient()
        a, b = socket.socketpair()

        with a, b:
            a.settimeout(2)
            b.settimeout(2)
            client._socket = a

            event = {
                "type": "event",
                "event": "test_notification",
                "data": {"value": 123},
            }

            self.assertEqual(client.poll_events(), [])

            send_message(b, event)

            self.assertEqual(client.poll_events(), [event])
            self.assertEqual(client.poll_events(), [])

            client._close()

    def test_request_id_mismatch(self) -> None:
        """Verify rejection of a mismatched response identifier."""
        client = MessengerClient()
        a, b = socket.socketpair()

        with a, b, ThreadPoolExecutor(max_workers=1) as pool:
            a.settimeout(2)
            b.settimeout(2)
            client._socket = a

            future = pool.submit(client.ping)
            request = receive_message(b)

            self.assertEqual(request["type"], "ping")
            self.assertIsInstance(request["request_id"], str)

            send_message(b, {
                "type": "pong",
                "request_id": "incorrect",
            })

            with self.assertRaisesRegex(
                ValueError, "Unexpected response ID",
            ):
                future.result(timeout=5)

            self.assertIsNone(client.client_id)
            self.assertIsNone(client._socket)

    def test_idle_connection(self) -> None:
        """Verify that inactive connections are closed and removed."""
        registry = ClientRegistry()
        sessions = SessionRegistry()
        limiter = LoginLimiter()

        with TemporaryDirectory() as directory:
            path = Path(directory)
            generate_certificate(path)

            database = Database(path / "test.db")
            auth = AuthService(database)
            contacts = ContactService(database)

            server_context = create_server_context(
                path / "server.crt", path / "server.key",
            )

            client_context = create_client_context(path / "server.crt")

            a, b = socket.socketpair()

            with a, b:
                b.settimeout(5)

                worker = threading.Thread(
                    target=handle_client,
                    args=(
                        a, ("127.0.0.1", 0), registry,
                        auth, server_context, sessions, limiter,
                        contacts,
                    ),
                    kwargs={"idle_timeout": 0.5},
                    daemon=True,
                )
                worker.start()

                with client_context.wrap_socket(
                    b, server_hostname="localhost",
                ) as client:
                    welcome = receive_message(client)

                    self.assertEqual(welcome["type"], "welcome")

                    self.assertTrue(registry.queue_event(
                        welcome["client_id"],
                        "test_event",
                        {"text": "Hello!"},
                    ))

                    self.assertEqual(receive_message(client), {
                        "type": "event",
                        "event": "test_event",
                        "data": {"text": "Hello!"},
                    })

                    send_message(client, {
                        "type": "ping",
                        "request_id": "test-ping",
                    })

                    self.assertEqual(receive_message(client), {
                        "type": "pong",
                        "request_id": "test-ping",
                    })

                    send_message(client, {
                        "type": "unsupported",
                        "request_id": "test-error",
                    })

                    response = receive_message(client)

                    self.assertEqual(response["type"], "error")
                    self.assertEqual(
                        response["request_id"], "test-error",
                    )

                    worker.join(timeout=5)

                    self.assertFalse(worker.is_alive())
                    self.assertEqual(registry.count(), 0)
                    self.assertEqual(sessions.count(), 0)


if __name__ == "__main__":
    unittest.main()
