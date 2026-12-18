"""Define the length-prefixed JSON communication protocol."""

import json
import socket
import struct

HEADER_SIZE = 4
MAX_MESSAGE_SIZE = 10 * 1024 * 1024


def receive_exact(sock: socket.socket, size: int) -> bytes:
    """Receive exactly the requested number of bytes.

    Args:
        sock: Connected TCP socket.
        size: Number of bytes to receive.

    Returns:
        Received data as bytes.

    Raises:
        ConnectionError: If the connection closes during reception.
        OSError: If a socket operation fails.
    """
    data = bytearray()

    while len(data) < size:
        chunk = sock.recv(size - len(data))
        if not chunk:
            raise ConnectionError("Connection closed.")
        data.extend(chunk)

    return bytes(data)


def send_message(sock: socket.socket, message: dict) -> None:
    """Send a JSON message preceded by a four-byte length header.

    Args:
        sock: Connected TCP socket.
        message: JSON-serializable dictionary to transmit.

    Raises:
        ValueError: If the payload is too large or cannot be encoded.
        TypeError: If the message cannot be serialized.
        OSError: If transmission fails.
    """
    payload = json.dumps(message).encode("utf-8")

    if len(payload) > MAX_MESSAGE_SIZE:
        raise ValueError("Message is too large.")

    header = struct.pack("!I", len(payload))
    sock.sendall(header + payload)


def receive_message(sock: socket.socket) -> dict:
    """Receive and decode a length-prefixed JSON message.

    Args:
        sock: Connected TCP socket.

    Returns:
        Dictionary containing the decoded message.

    Raises:
        ValueError: If the message size, encoding or format is invalid.
        ConnectionError: If the connection closes during reception.
        OSError: If a socket operation fails.
    """
    header = receive_exact(sock, HEADER_SIZE)
    size = struct.unpack("!I", header)[0]

    if not 0 < size <= MAX_MESSAGE_SIZE:
        raise ValueError("Invalid message size.")

    message = json.loads(receive_exact(sock, size).decode("utf-8"))

    if not isinstance(message, dict):
        raise ValueError("Invalid message format.")

    return message
