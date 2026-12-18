"""Test TLS connections and server certificate verification."""

import socket
import ssl
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from server.generate_tls import generate_certificate
from shared.protocol import receive_message, send_message
from shared.tls import create_client_context, create_server_context


class TLSTests(unittest.TestCase):
    """Verify secure communication using local certificates."""

    def setUp(self) -> None:
        """Generate isolated TLS certificates for each test."""
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)

        path = Path(directory.name)

        generate_certificate(path)

        self.server_context = create_server_context(
            path / "server.crt", path / "server.key",
        )

        self.client_context = create_client_context(
            path / "server.crt",
        )

    def _serve(self, connection: socket.socket) -> None:
        """Accept a TLS connection and send a welcome message.

        Args:
            connection: Connected server-side TCP socket.
        """
        with self.server_context.wrap_socket(
            connection, server_side=True,
        ) as secure_connection:
            send_message(secure_connection, {"type": "welcome"})

    def _exchange(self, hostname: str) -> str:
        """Establish a TLS connection and receive a message.

        Args:
            hostname: Server identity expected by the client.

        Returns:
            Type of the message received from the server.
        """
        server_socket, client_socket = socket.socketpair()

        with server_socket, client_socket:
            server_socket.settimeout(5)
            client_socket.settimeout(5)

            with ThreadPoolExecutor(max_workers=1) as executor:
                future = executor.submit(self._serve, server_socket)

                with self.client_context.wrap_socket(
                    client_socket, server_hostname=hostname,
                ) as secure_client:
                    message = receive_message(secure_client)

                future.result()

        return str(message["type"])

    def test_secure_connection(self) -> None:
        """Verify message transmission through a TLS connection."""
        self.assertEqual(self._exchange("localhost"), "welcome")

    def test_ip_address(self) -> None:
        """Verify certificate validation using the local IP address."""
        self.assertEqual(self._exchange("127.0.0.1"), "welcome")

    def test_invalid_hostname(self) -> None:
        """Reject certificates that do not match the hostname."""
        with self.assertRaises(ssl.SSLCertVerificationError):
            self._exchange("invalid.example.com")


if __name__ == "__main__":
    unittest.main()
