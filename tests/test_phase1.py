"""Test message framing, concurrent connections and client cleanup."""

import socket
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor

from client.network import MessengerClient
from server.client_registry import ClientRegistry
from server.main import handle_client
from shared.protocol import receive_message, send_message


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
        """Verify concurrent connections, unique IDs and cleanup."""
        registry = ClientRegistry()
        clients = [MessengerClient() for _ in range(3)]
        workers: list[threading.Thread] = []

        with socket.socket() as listener:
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
                            args=(connection, address, registry),
                            daemon=True,
                        )
                        workers.append(worker)
                        worker.start()

                    ids = [future.result(timeout=5) for future in futures]

                    self.assertEqual(len(set(ids)), 3)
                    self.assertEqual(registry.count(), 3)
                    self.assertTrue(all(c.ping() for c in clients))

                    clients[0].disconnect()
                    self.assertTrue(clients[1].ping())

                finally:
                    for client in clients:
                        client.disconnect()
                    for worker in workers:
                        worker.join(timeout=5)

                self.assertEqual(registry.count(), 0)


if __name__ == "__main__":
    unittest.main()
