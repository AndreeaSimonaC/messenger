"""Manage client TCP communication independently of the UI."""

import socket

from shared.protocol import receive_message, send_message


class MessengerClient:
    """Manage a synchronous TCP connection to the Port2K server.

    Attributes:
        client_id: Temporary client ID, or None if disconnected.
    """

    def __init__(self) -> None:
        """Initialize a disconnected client without an ID."""
        self._socket: socket.socket | None = None
        self.client_id: str | None = None

    def connect(self, host: str = "127.0.0.1", port: int = 5050) -> str:
        """Connect to the server and receive a temporary client ID.

        Args:
            host: Server hostname or IP address.
            port: Server TCP port.

        Returns:
            Temporary client identifier assigned by the server.

        Raises:
            RuntimeError: If the client is already connected.
            ValueError: If the server welcome message is invalid.
            OSError: If connection or communication fails.
            OverflowError: If the port is outside the valid range.
        """
        if self._socket is not None:
            raise RuntimeError("Already connected.")

        connection = socket.create_connection((host, port), timeout=5)

        try:
            welcome = receive_message(connection)
            client_id = welcome.get("client_id")

            if (welcome.get("type") != "welcome"
                    or not isinstance(client_id, str)):
                raise ValueError("Invalid server welcome.")

        except (OSError, ValueError):
            connection.close()
            raise

        self._socket = connection
        self.client_id = client_id
        return client_id

    def ping(self) -> bool:
        """Send a ping request and check the server response.

        Returns:
            True if the server responds with pong, otherwise False.

        Raises:
            ConnectionError: If no active connection exists.
            OSError: If socket communication fails.
            ValueError: If the received message is invalid.
        """
        if self._socket is None:
            raise ConnectionError("Not connected.")

        send_message(self._socket, {"type": "ping"})
        response = receive_message(self._socket)
        return response.get("type") == "pong"

    def disconnect(self) -> None:
        """Notify the server, close the socket and clear the ID."""
        if self._socket is None:
            return

        try:
            send_message(self._socket, {"type": "disconnect"})
        except OSError:
            pass
        finally:
            self._socket.close()
            self._socket = None
            self.client_id = None
