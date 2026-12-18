"""Test authenticated session registration and synchronization."""

import unittest
from concurrent.futures import ThreadPoolExecutor

from server.session_registry import SessionRegistry


class SessionRegistryTests(unittest.TestCase):
    """Verify session ownership and duplicate prevention."""

    def setUp(self) -> None:
        """Initialize an isolated registry and sample user."""
        self.registry = SessionRegistry()
        self.user = {
            "user_id": "user-001",
            "username": "andreea",
            "display_name": "Andreea",
            "status": "Available",
        }

    def test_register_session(self) -> None:
        """Verify successful registration and session retrieval."""
        self.assertTrue(
            self.registry.register("client-001", self.user),
        )
        self.assertEqual(self.registry.count(), 1)

        session = self.registry.get("user-001")

        self.assertIsNotNone(session)
        self.assertEqual(session["client_id"], "client-001")

        session["status"] = "Offline"
        stored = self.registry.get("user-001")
        self.assertIsNotNone(stored)
        self.assertEqual(stored["status"], "Available")

    def test_duplicate_account(self) -> None:
        """Prevent concurrent sessions for the same account."""
        self.registry.register("client-001", self.user)

        self.assertFalse(
            self.registry.register("client-002", self.user),
        )
        self.assertEqual(self.registry.count(), 1)

    def test_duplicate_connection(self) -> None:
        """Prevent multiple accounts from using one connection."""
        self.registry.register("client-001", self.user)

        another = {**self.user, "user_id": "user-002"}

        self.assertFalse(
            self.registry.register("client-001", another),
        )

    def test_unregister_session(self) -> None:
        """Allow only the owning connection to remove a session."""
        self.registry.register("client-001", self.user)

        self.registry.unregister("user-001", "client-002")
        self.assertEqual(self.registry.count(), 1)

        self.registry.unregister("user-001", "client-001")
        self.assertEqual(self.registry.count(), 0)
        self.assertIsNone(self.registry.get("user-001"))

    def test_concurrent_registration(self) -> None:
        """Allow only one simultaneous registration per account."""
        with ThreadPoolExecutor(max_workers=5) as pool:
            futures = [
                pool.submit(
                    self.registry.register,
                    f"client-{index}", self.user,
                )
                for index in range(5)
            ]

            results = [future.result() for future in futures]

        self.assertEqual(sum(results), 1)
        self.assertEqual(self.registry.count(), 1)


if __name__ == "__main__":
    unittest.main()
