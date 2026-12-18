"""Test authentication attempt limits and expiration."""

import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock

from server.login_limiter import LoginLimiter


class LoginLimiterTests(unittest.TestCase):
    """Verify login throttling across concurrent clients."""

    def setUp(self) -> None:
        """Initialize a login limiter with a simulated clock."""
        self.clock = Mock(return_value=100.0)
        self.limiter = LoginLimiter(clock=self.clock)

    def test_attempt_limit(self) -> None:
        """Reject attempts after reaching the configured limit."""
        for _ in range(5):
            self.assertTrue(self.limiter.allow_attempt("andreea"))

        self.assertFalse(self.limiter.allow_attempt("andreea"))

    def test_expiration(self) -> None:
        """Allow new attempts after the observation window expires."""
        for _ in range(5):
            self.limiter.allow_attempt("andreea")

        self.clock.return_value = 159.0
        self.assertFalse(self.limiter.allow_attempt("andreea"))

        self.clock.return_value = 160.0
        self.assertTrue(self.limiter.allow_attempt("andreea"))

    def test_reset(self) -> None:
        """Clear previous attempts after successful authentication."""
        for _ in range(5):
            self.limiter.allow_attempt("andreea")

        self.limiter.reset("andreea")

        self.assertTrue(self.limiter.allow_attempt("andreea"))

    def test_independent_accounts(self) -> None:
        """Maintain separate attempt limits for different accounts."""
        for _ in range(5):
            self.limiter.allow_attempt("andreea")

        self.assertFalse(self.limiter.allow_attempt("andreea"))
        self.assertTrue(self.limiter.allow_attempt("another"))

    def test_case_insensitive_limit(self) -> None:
        """Apply the same limit to normalized usernames."""
        for _ in range(5):
            self.limiter.allow_attempt("andreea")

        self.assertFalse(self.limiter.allow_attempt("ANDREEA"))
        self.assertFalse(self.limiter.allow_attempt(" andreea "))

    def test_concurrent_attempts(self) -> None:
        """Prevent concurrent requests from exceeding the limit."""
        with ThreadPoolExecutor(max_workers=5) as pool:
            futures = [
                pool.submit(self.limiter.allow_attempt, "andreea")
                for _ in range(10)
            ]

            results = [future.result() for future in futures]

        self.assertEqual(sum(results), 5)


if __name__ == "__main__":
    unittest.main()
