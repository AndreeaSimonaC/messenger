"""Manage authenticated Port2K sessions across concurrent clients."""

from threading import Lock


class SessionRegistry:
    """Maintain a thread-safe registry of authenticated accounts."""

    def __init__(self) -> None:
        """Initialize an empty session registry."""
        self._sessions: dict[str, dict[str, str]] = {}
        self._lock = Lock()

    def register(self, client_id: str, user: dict[str, str]) -> bool:
        """Register an authenticated account.

        Args:
            client_id: Temporary identifier of the connection.
            user: Authenticated user profile and presence status.

        Returns:
            True if registered, otherwise False.
        """
        user_id = user["user_id"]

        with self._lock:
            if user_id in self._sessions:
                return False

            if any(session["client_id"] == client_id
                   for session in self._sessions.values()):
                return False

            self._sessions[user_id] = {
                **user,
                "client_id": client_id,
            }

            return True

    def unregister(self, user_id: str, client_id: str) -> None:
        """Remove a session owned by the specified connection.

        Args:
            user_id: Permanent identifier of the account.
            client_id: Identifier of the owning connection.
        """
        with self._lock:
            session = self._sessions.get(user_id)

            if session is not None and session["client_id"] == client_id:
                del self._sessions[user_id]

    def get(self, user_id: str) -> dict[str, str] | None:
        """Retrieve an authenticated user session.

        Args:
            user_id: Permanent identifier of the account.

        Returns:
            Copy of the session or None if not authenticated.
        """
        with self._lock:
            session = self._sessions.get(user_id)
            return session.copy() if session is not None else None

    def count(self) -> int:
        """Return the number of authenticated accounts.

        Returns:
            Number of active authenticated sessions.
        """
        with self._lock:
            return len(self._sessions)

    def update_status(
        self, user_id: str, client_id: str, status: str,
    ) -> bool:
        """Update the presence of an authenticated session.

        Args:
            user_id: Permanent identifier of the account.
            client_id: Identifier of the owning connection.
            status: Requested presence status.

        Returns:
            True if updated, otherwise False.
        """
        if status not in (
            "Available", "Busy", "Away", "Invisible",
        ):
            return False

        with self._lock:
            session = self._sessions.get(user_id)

            if session is None or session["client_id"] != client_id:
                return False

            session["status"] = status

            return True

    def update_display_name(
        self, user_id: str, client_id: str, display_name: str,
    ) -> bool:
        """Update the public name of an authenticated session.

        Args:
            user_id: Permanent identifier of the account.
            client_id: Identifier of the owning connection.
            display_name: Validated public display name.

        Returns:
            True if the session was updated, otherwise False.
        """
        with self._lock:
            session = self._sessions.get(user_id)

            if session is None or session["client_id"] != client_id:
                return False

            session["display_name"] = display_name

            return True
