"""Manage active client connections using a thread-safe registry."""

import socket
import threading
import uuid
from queue import Empty, Full, Queue

EVENT_QUEUE_SIZE = 64


class ClientRegistry:
    """Associate temporary UUID4 identifiers with active client sockets.

    Use a lock to protect the registry from concurrent access.
    """

    def __init__(self) -> None:
        """Initialize an empty client dictionary and a lock."""
        self._clients: dict[str, socket.socket] = {}
        self._events: dict[str, Queue[dict[str, object]]] = {}
        self._lock = threading.Lock()

    def register(self, connection: socket.socket) -> str:
        """Register a connection and assign a unique client ID.

        Args:
            connection: Connected client socket.

        Returns:
            Unique temporary UUID4 identifier as a string.
        """
        with self._lock:
            client_id = str(uuid.uuid4())

            while client_id in self._clients:
                client_id = str(uuid.uuid4())

            self._clients[client_id] = connection
            self._events[client_id] = Queue(EVENT_QUEUE_SIZE)
            return client_id

    def unregister(self, client_id: str) -> None:
        """Remove a client from the registry if it exists.

        Args:
            client_id: Identifier of the client to remove.
        """
        with self._lock:
            self._clients.pop(client_id, None)
            self._events.pop(client_id, None)

    def count(self) -> int:
        """Return the number of registered client connections.

        Returns:
            Number of active connections.
        """
        with self._lock:
            return len(self._clients)

    def connections(self) -> list[socket.socket]:
        """Return a snapshot of the active client sockets.

        Returns:
            List of currently registered sockets.
        """
        with self._lock:
            return list(self._clients.values())

    def queue_event(
        self, client_id: str, event: str,
        data: dict[str, object],
    ) -> bool:
        """Queue an asynchronous event for a connected client.

        Args:
            client_id: Identifier of the recipient connection.
            event: Name of the event.
            data: Event payload.

        Returns:
            True if queued, otherwise False if unavailable or full.
        """
        message: dict[str, object] = {
            "type": "event",
            "event": event,
            "data": data.copy(),
        }

        with self._lock:
            events = self._events.get(client_id)

            if events is None:
                return False

            try:
                events.put_nowait(message)
            except Full:
                return False

            return True

    def next_event(self, client_id: str) -> dict[str, object] | None:
        """Retrieve the next queued event without blocking.

        Args:
            client_id: Identifier of the recipient connection.

        Returns:
            Next event or None if no event is available.
        """
        with self._lock:
            events = self._events.get(client_id)

            if events is None:
                return None

            try:
                return events.get_nowait()
            except Empty:
                return None
