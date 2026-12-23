"""Manage trusted contact identities and key change detection."""

import sqlite3
from contextlib import closing
from enum import StrEnum
from pathlib import Path

from client.identity_verification import (
    identity_fingerprint,
    normalize_fingerprint,
    verify_fingerprint,
)
from client.key_store import KEYS_DIR
from shared.message_validation import validate_identifier


class TrustStatus(StrEnum):
    """Represent the trust state of a contact identity."""

    UNVERIFIED = "unverified"
    VERIFIED = "verified"
    CHANGED = "changed"


class IdentityChangedError(ValueError):
    """Represent an unexpected contact identity change."""


class ContactTrustStore:
    """Persist trusted fingerprints for one account."""

    def __init__(
        self, user_id: str, root: Path = KEYS_DIR,
    ) -> None:
        """Initialize the account-specific trust database."""
        validate_identifier(user_id, "user ID")

        self.user_id = user_id
        self.path = root / user_id / "trusted_contacts.db"
        self.path.parent.mkdir(parents=True, exist_ok=True)

        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS trusted_contacts (
                    contact_id TEXT PRIMARY KEY NOT NULL,
                    fingerprint TEXT NOT NULL,
                    verified INTEGER NOT NULL DEFAULT 0,
                    changed INTEGER NOT NULL DEFAULT 0,
                    CHECK (verified IN (0, 1)),
                    CHECK (changed IN (0, 1))
                )
            """)

    def _fingerprint(
        self,
        contact_id: str,
        public_keys: dict[str, str],
    ) -> str:
        """Validate a contact and return its normalized fingerprint."""
        validate_identifier(contact_id, "contact ID")

        if contact_id == self.user_id:
            raise ValueError("Invalid contact identity.")

        return normalize_fingerprint(
            identity_fingerprint(contact_id, public_keys),
        )

    def observe(
        self,
        contact_id: str,
        public_keys: dict[str, str],
    ) -> TrustStatus:
        """Record a new identity or detect an unexpected change."""
        fingerprint = self._fingerprint(contact_id, public_keys)

        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute("BEGIN IMMEDIATE")

            conn.execute(
                """
                INSERT INTO trusted_contacts (
                    contact_id, fingerprint
                )
                VALUES (?, ?)
                ON CONFLICT(contact_id) DO NOTHING
                """,
                (contact_id, fingerprint),
            )

            stored = conn.execute(
                """
                SELECT fingerprint, verified, changed
                FROM trusted_contacts
                WHERE contact_id = ?
                """,
                (contact_id,),
            ).fetchone()

            if stored[0] != fingerprint:
                conn.execute(
                    """
                    UPDATE trusted_contacts
                    SET verified = 0, changed = 1
                    WHERE contact_id = ?
                    """,
                    (contact_id,),
                )
                return TrustStatus.CHANGED

            if stored[2]:
                return TrustStatus.CHANGED

            if stored[1]:
                return TrustStatus.VERIFIED

            return TrustStatus.UNVERIFIED

    def verify(
        self,
        contact_id: str,
        public_keys: dict[str, str],
        expected: str,
    ) -> bool:
        """Confirm an independently verified contact fingerprint."""
        fingerprint = self._fingerprint(contact_id, public_keys)

        if not verify_fingerprint(
            contact_id, public_keys, expected,
        ):
            return False

        with closing(sqlite3.connect(self.path)) as conn, conn:
            conn.execute(
                """
                INSERT INTO trusted_contacts (
                    contact_id, fingerprint, verified, changed
                )
                VALUES (?, ?, 1, 0)
                ON CONFLICT(contact_id) DO UPDATE SET
                    fingerprint = excluded.fingerprint,
                    verified = 1,
                    changed = 0
                """,
                (contact_id, fingerprint),
            )

        return True

    def require_usable(
        self,
        contact_id: str,
        public_keys: dict[str, str],
    ) -> TrustStatus:
        """Reject identities that require manual reverification."""
        status = self.observe(contact_id, public_keys)

        if status == TrustStatus.CHANGED:
            raise IdentityChangedError(
                "Contact identity changed. Verification required.",
            )

        return status
