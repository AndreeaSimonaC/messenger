"""Limit repeated authentication attempts across client connections."""

from collections import deque
from collections.abc import Callable
from threading import Lock
from time import monotonic

MAX_ATTEMPTS = 5
WINDOW_SECONDS = 60.0
MAX_TRACKED_USERS = 4096


class LoginLimiter:
    """Track login attempts across client connections."""

    def __init__(
        self,
        max_attempts: int = MAX_ATTEMPTS,
        window_seconds: float = WINDOW_SECONDS,
        clock: Callable[[], float] = monotonic,
    ) -> None:
        """Initialize a thread-safe login limiter.

        Args:
            max_attempts: Maximum attempts within the time window.
            window_seconds: Duration of the observation window.
            clock: Monotonic time source used for expiration.

        Raises:
            ValueError: If limits are invalid.
        """
        if max_attempts < 1 or window_seconds <= 0:
            raise ValueError("Invalid login limits.")

        self._max_attempts = max_attempts
        self._window_seconds = window_seconds
        self._clock = clock
        self._attempts: dict[str, deque[float]] = {}
        self._lock = Lock()

    def _prune(self, now: float) -> None:
        """Remove expired attempts while the registry lock is held.

        Args:
            now: Current monotonic time.
        """
        for username, attempts in list(self._attempts.items()):
            while attempts and now - attempts[0] >= self._window_seconds:
                attempts.popleft()

            if not attempts:
                del self._attempts[username]

    def allow_attempt(self, username: str) -> bool:
        """Reserve a login attempt if the account is below its limit.

        Args:
            username: Account username to authenticate.

        Returns:
            True if the attempt is allowed, otherwise False.
        """
        username = username.strip().lower()

        with self._lock:
            now = self._clock()
            self._prune(now)

            if (username not in self._attempts
                    and len(self._attempts) >= MAX_TRACKED_USERS):
                return False

            attempts = self._attempts.setdefault(username, deque())

            if len(attempts) >= self._max_attempts:
                return False

            attempts.append(now)
            return True

    def reset(self, username: str) -> None:
        """Clear recent attempts after successful authentication.

        Args:
            username: Successfully authenticated account username.
        """
        with self._lock:
            self._attempts.pop(username.strip().lower(), None)
