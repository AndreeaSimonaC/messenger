"""Manage persistent Port2K accounts and friendships in SQLite."""

import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from shared.key_validation import validate_public_key
from shared.message_validation import validate_identifier
from shared.protocol import MAX_MESSAGE_SIZE

ROOT_DIR = Path(__file__).resolve().parents[1]
DATABASE_PATH = ROOT_DIR / "data" / "port2k.db"


class BlockedContactError(ValueError):
    """Represent a friendship prevented by a contact block."""


class Database:
    """Manage database connections, user accounts and friendships."""

    def __init__(self, path: Path = DATABASE_PATH) -> None:
        """Initialize the database and create the required tables.

        Args:
            path: Location of the SQLite database file.
        """
        self._path = path
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    def _connect(self) -> sqlite3.Connection:
        """Open a new SQLite connection.

        Returns:
            Database connection with named column access.
        """
        connection = sqlite3.connect(self._path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def initialize(self) -> None:
        """Create the required tables if they do not already exist."""
        with closing(self._connect()) as connection, connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    user_id TEXT PRIMARY KEY NOT NULL,
                    username TEXT COLLATE NOCASE UNIQUE NOT NULL,
                    display_name TEXT NOT NULL,
                    email TEXT COLLATE NOCASE UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    status_message TEXT NOT NULL DEFAULT '',
                    avatar TEXT NOT NULL DEFAULT ''
                )
            """)
            connection.execute("""
                CREATE TABLE IF NOT EXISTS public_keys (
                    user_id TEXT PRIMARY KEY NOT NULL,
                    exchange_key TEXT NOT NULL,
                    signing_key TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY (user_id)
                        REFERENCES users(user_id) ON DELETE CASCADE
                )
            """)

            columns = connection.execute("PRAGMA table_info(users)")
            if not any(row["name"] == "status_message" for row in columns):
                connection.execute(
                    "ALTER TABLE users ADD COLUMN "
                    "status_message TEXT NOT NULL DEFAULT ''"
                )

            columns = connection.execute("PRAGMA table_info(users)")
            if not any(row["name"] == "avatar" for row in columns):
                connection.execute(
                    "ALTER TABLE users ADD COLUMN "
                    "avatar TEXT NOT NULL DEFAULT ''"
                )

            connection.execute("""
                CREATE TABLE IF NOT EXISTS friendships (
                    friendship_id TEXT PRIMARY KEY NOT NULL,
                    sender_id TEXT NOT NULL,
                    receiver_id TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (sender_id)
                        REFERENCES users(user_id) ON DELETE CASCADE,
                    FOREIGN KEY (receiver_id)
                        REFERENCES users(user_id) ON DELETE CASCADE,
                    CHECK (sender_id != receiver_id),
                    CHECK (status IN ('pending', 'accepted', 'declined'))
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS blocked_contacts (
                    blocker_id TEXT NOT NULL,
                    blocked_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    PRIMARY KEY (blocker_id, blocked_id),
                    FOREIGN KEY (blocker_id)
                        REFERENCES users(user_id) ON DELETE CASCADE,
                    FOREIGN KEY (blocked_id)
                        REFERENCES users(user_id) ON DELETE CASCADE,
                    CHECK (blocker_id != blocked_id)
                )
            """)

            connection.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS idx_friendships_pair
                ON friendships (
                    MIN(sender_id, receiver_id),
                    MAX(sender_id, receiver_id)
                )
            """)

            connection.execute("""
                CREATE TABLE IF NOT EXISTS pending_messages (
                    message_id TEXT PRIMARY KEY NOT NULL,
                    friendship_id TEXT NOT NULL,
                    sender_id TEXT NOT NULL,
                    recipient_id TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    content TEXT NOT NULL,
                    FOREIGN KEY (friendship_id)
                        REFERENCES friendships(friendship_id)
                        ON DELETE CASCADE,
                    FOREIGN KEY (sender_id)
                        REFERENCES users(user_id) ON DELETE CASCADE,
                    FOREIGN KEY (recipient_id)
                        REFERENCES users(user_id) ON DELETE CASCADE,
                    CHECK (sender_id != recipient_id)
                )
            """)

            connection.execute("""
                CREATE INDEX IF NOT EXISTS idx_pending_recipient
                ON pending_messages (recipient_id, timestamp)
            """)


    def create_user(
        self,
        username: str,
        display_name: str,
        email: str,
        password_hash: str,
    ) -> str:
        """Insert a new user account into the database.

        Args:
            username: Unique account username.
            display_name: Public name displayed in the application.
            email: Unique email address.
            password_hash: Previously computed password hash.

        Returns:
            Permanent identifier assigned to the new user.

        Raises:
            sqlite3.IntegrityError: If account constraints are violated.
        """
        user_id = str(uuid4())
        created_at = datetime.now(timezone.utc).isoformat()

        with closing(self._connect()) as connection, connection:
            connection.execute(
                """
                INSERT INTO users (
                    user_id, username, display_name,
                    email, password_hash, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    user_id, username, display_name,
                    email, password_hash, created_at,
                ),
            )

        return user_id

    def get_user_by_username(self, username: str) -> sqlite3.Row | None:
        """Find an account using its username.

        Args:
            username: Username to search for.

        Returns:
            Matching user record or None if not found.
        """
        with closing(self._connect()) as connection:
            return connection.execute(
                "SELECT * FROM users WHERE username = ?",
                (username,),
            ).fetchone()

    def get_user_by_email(self, email: str) -> sqlite3.Row | None:
        """Find an account using its email address.

        Args:
            email: Email address to search for.

        Returns:
            Matching user record or None if not found.
        """
        with closing(self._connect()) as connection:
            return connection.execute(
                "SELECT * FROM users WHERE email = ?",
                (email,),
            ).fetchone()

    def get_user_by_id(self, user_id: str) -> sqlite3.Row | None:
        """Find an account using its permanent identifier.

        Args:
            user_id: Permanent identifier of the account.

        Returns:
            Matching user record or None if not found.
        """
        with closing(self._connect()) as connection:
            return connection.execute(
                "SELECT * FROM users WHERE user_id = ?",
                (user_id,),
            ).fetchone()

    def create_friend_request(
        self, sender_id: str, receiver_id: str,
    ) -> str:
        """Create a pending friendship request.

        Args:
            sender_id: Identifier of the requesting user.
            receiver_id: Identifier of the receiving user.

        Returns:
            Identifier assigned to the friendship request.

        Raises:
            sqlite3.IntegrityError: If friendship constraints fail.
            BlockedContactError: If either account blocks the other.
        """
        friendship_id = str(uuid4())
        created_at = datetime.now(timezone.utc).isoformat()

        with closing(self._connect()) as connection, connection:
            connection.execute("BEGIN IMMEDIATE")

            if self._has_block(connection, sender_id, receiver_id):
                raise BlockedContactError("Contact unavailable.")

            connection.execute(
                """
                INSERT INTO friendships (
                    friendship_id, sender_id, receiver_id,
                    status, created_at, updated_at
                )
                VALUES (?, ?, ?, 'pending', ?, ?)
                """,
                (
                    friendship_id, sender_id, receiver_id,
                    created_at, created_at,
                ),
            )

        return friendship_id

    def get_friendship(self, friendship_id: str) -> sqlite3.Row | None:
        """Find a friendship using its identifier.

        Args:
            friendship_id: Identifier of the friendship.

        Returns:
            Matching friendship or None if not found.
        """
        with closing(self._connect()) as connection:
            return connection.execute(
                "SELECT * FROM friendships WHERE friendship_id = ?",
                (friendship_id,),
            ).fetchone()

    def get_friendship_between(
        self, user_id: str, other_id: str,
    ) -> sqlite3.Row | None:
        """Find an existing relationship between two accounts.

        Args:
            user_id: Identifier of the first account.
            other_id: Identifier of the second account.

        Returns:
            Matching friendship or None if not found.
        """
        with closing(self._connect()) as connection:
            return connection.execute(
                """
                SELECT * FROM friendships
                WHERE (sender_id = ? AND receiver_id = ?)
                   OR (sender_id = ? AND receiver_id = ?)
                """,
                (user_id, other_id, other_id, user_id),
            ).fetchone()

    def get_pending_requests(self, user_id: str) -> list[sqlite3.Row]:
        """Retrieve incoming pending friend requests.

        Args:
            user_id: Identifier of the receiving account.

        Returns:
            Pending requests with public sender information.
        """
        with closing(self._connect()) as connection:
            return connection.execute(
                """
                SELECT f.friendship_id, f.sender_id,
                       u.username, u.display_name, f.created_at
                FROM friendships AS f
                JOIN users AS u ON u.user_id = f.sender_id
                WHERE f.receiver_id = ? AND f.status = 'pending'
                ORDER BY f.created_at DESC
                """,
                (user_id,),
            ).fetchall()

    def respond_to_friend_request(
        self, friendship_id: str, receiver_id: str, accepted: bool,
    ) -> bool:
        """Accept or decline an incoming pending friend request.

        Args:
            friendship_id: Identifier of the friendship request.
            receiver_id: Identifier of the receiving account.
            accepted: Whether the request is accepted.

        Returns:
            True if the request was updated, otherwise False.
        """
        status = "accepted" if accepted else "declined"
        updated_at = datetime.now(timezone.utc).isoformat()

        with closing(self._connect()) as connection, connection:
            cursor = connection.execute(
                """
                UPDATE friendships
                SET status = ?, updated_at = ?
                WHERE friendship_id = ?
                  AND receiver_id = ?
                  AND status = 'pending'
                """,
                (status, updated_at, friendship_id, receiver_id),
            )

            return cursor.rowcount == 1

    def get_friends(self, user_id: str) -> list[sqlite3.Row]:
        """Retrieve public profiles of accepted friends.

        Args:
            user_id: Identifier of the requesting account.

        Returns:
            Accepted friends ordered by username.
        """
        with closing(self._connect()) as connection:
            return connection.execute(
                """
                SELECT f.friendship_id, u.user_id,
                       u.username, u.display_name,
                       u.status_message, u.avatar
                FROM friendships AS f
                JOIN users AS u ON u.user_id = CASE
                    WHEN f.sender_id = ? THEN f.receiver_id
                    ELSE f.sender_id
                END
                WHERE f.status = 'accepted'
                  AND (f.sender_id = ? OR f.receiver_id = ?)
                ORDER BY u.username COLLATE NOCASE
                """,
                (user_id, user_id, user_id),
            ).fetchall()

    def remove_friend(self, user_id: str, friend_id: str) -> bool:
        """Remove an accepted friendship between two accounts.

        Args:
            user_id: Identifier of the requesting account.
            friend_id: Identifier of the friend to remove.

        Returns:
            True if a friendship was removed, otherwise False.
        """
        with closing(self._connect()) as connection, connection:
            cursor = connection.execute(
                """
                DELETE FROM friendships
                WHERE status = 'accepted'
                  AND (
                      (sender_id = ? AND receiver_id = ?)
                      OR (sender_id = ? AND receiver_id = ?)
                  )
                """,
                (user_id, friend_id, friend_id, user_id),
            )

            return cursor.rowcount == 1

    def update_status_message(self, user_id: str, message: str) -> bool:
        """Save the personal status message of an account.

        Args:
            user_id: Permanent identifier of the account.
            message: Validated personal status message.

        Returns:
            True if the account was updated, otherwise False.
        """
        with closing(self._connect()) as connection, connection:
            cursor = connection.execute(
                "UPDATE users SET status_message = ? WHERE user_id = ?",
                (message, user_id),
            )

            return cursor.rowcount == 1

    def update_profile(
        self, user_id: str, display_name: str, avatar: str,
    ) -> bool:
        """Update the public profile of an existing account.

        Args:
            user_id: Permanent identifier of the account.
            display_name: Validated public display name.
            avatar: Validated Base64 avatar or an empty string.

        Returns:
            True if the account was updated, otherwise False.
        """
        with closing(self._connect()) as connection, connection:
            cursor = connection.execute(
                """
                UPDATE users
                SET display_name = ?, avatar = ?
                WHERE user_id = ?
                """,
                (display_name, avatar, user_id),
            )

            return cursor.rowcount == 1

    @staticmethod
    def _has_block(
        connection: sqlite3.Connection, user_id: str, other_id: str,
    ) -> bool:
        """Check whether either account blocks the other.

        Args:
            connection: Active SQLite database connection.
            user_id: Identifier of the first account.
            other_id: Identifier of the second account.

        Returns:
            True if a block exists in either direction.
        """
        row = connection.execute(
            """
            SELECT 1 FROM blocked_contacts
            WHERE (blocker_id = ? AND blocked_id = ?)
               OR (blocker_id = ? AND blocked_id = ?)
            """,
            (user_id, other_id, other_id, user_id),
        ).fetchone()

        return row is not None

    def is_blocked_between(self, user_id: str, other_id: str) -> bool:
        """Check whether communication is blocked between accounts.

        Args:
            user_id: Identifier of the first account.
            other_id: Identifier of the second account.

        Returns:
            True if a block exists in either direction.
        """
        with closing(self._connect()) as connection:
            return self._has_block(connection, user_id, other_id)

    def block_user(self, blocker_id: str, blocked_id: str) -> None:
        """Block an account and remove existing friendship records.

        Args:
            blocker_id: Identifier of the blocking account.
            blocked_id: Identifier of the blocked account.

        Raises:
            sqlite3.IntegrityError: If account constraints fail.
        """
        created_at = datetime.now(timezone.utc).isoformat()

        with closing(self._connect()) as connection, connection:
            connection.execute("BEGIN IMMEDIATE")

            connection.execute(
                """
                INSERT INTO blocked_contacts (
                    blocker_id, blocked_id, created_at
                )
                VALUES (?, ?, ?)
                ON CONFLICT (blocker_id, blocked_id) DO NOTHING
                """,
                (blocker_id, blocked_id, created_at),
            )

            connection.execute(
                """
                DELETE FROM friendships
                WHERE (sender_id = ? AND receiver_id = ?)
                   OR (sender_id = ? AND receiver_id = ?)
                """,
                (blocker_id, blocked_id, blocked_id, blocker_id),
            )

    def unblock_user(self, blocker_id: str, blocked_id: str) -> bool:
        """Remove a block created by the requesting account.

        Args:
            blocker_id: Identifier of the blocking account.
            blocked_id: Identifier of the blocked account.

        Returns:
            True if the block was removed, otherwise False.
        """
        with closing(self._connect()) as connection, connection:
            cursor = connection.execute(
                """
                DELETE FROM blocked_contacts
                WHERE blocker_id = ? AND blocked_id = ?
                """,
                (blocker_id, blocked_id),
            )

            return cursor.rowcount == 1

    def get_blocked_users(self, user_id: str) -> list[sqlite3.Row]:
        """Retrieve the accounts blocked by the requesting user.

        Args:
            user_id: Identifier of the requesting account.

        Returns:
            Blocked account identifiers and public names.
        """
        with closing(self._connect()) as connection:
            return connection.execute(
                """
                SELECT u.user_id, u.username, u.display_name
                FROM blocked_contacts AS b
                JOIN users AS u ON u.user_id = b.blocked_id
                WHERE b.blocker_id = ?
                ORDER BY u.username COLLATE NOCASE
                """,
                (user_id,),
            ).fetchall()

    def queue_pending_message(self, message: dict[str, str]) -> bool:
        """Store a message awaiting delivery to its recipient.

        Args:
            message: Validated message record.

        Returns:
            True if the message was queued, otherwise False.
        """
        sender_id = message["sender_id"]
        recipient_id = message["recipient_id"]

        with closing(self._connect()) as connection, connection:
            cursor = connection.execute(
                """
                INSERT INTO pending_messages (
                    message_id, friendship_id, sender_id,
                    recipient_id, timestamp, content
                )
                SELECT ?, friendship_id, ?, ?, ?, ?
                FROM friendships
                WHERE status = 'accepted'
                  AND (
                      (sender_id = ? AND receiver_id = ?)
                      OR (sender_id = ? AND receiver_id = ?)
                  )
                """,
                (
                    message["message_id"], sender_id, recipient_id,
                    message["timestamp"], message["content"],
                    sender_id, recipient_id,
                    recipient_id, sender_id,
                ),
            )

            return cursor.rowcount == 1

    def get_pending_messages(
        self, recipient_id: str,
    ) -> list[dict[str, str]]:
        """Retrieve a bounded batch of pending messages."""
        max_batch_bytes = MAX_MESSAGE_SIZE - 4096
        batch_bytes = 2
        messages = []

        with closing(self._connect()) as connection:
            rows = connection.execute(
                """
                SELECT message_id, sender_id, recipient_id,
                    timestamp, content
                FROM pending_messages
                WHERE recipient_id = ?
                ORDER BY timestamp, message_id
                LIMIT 32
                """,
                (recipient_id,),
            )

            for row in rows:
                record = dict(row)
                record_bytes = len(
                    json.dumps(record).encode("utf-8"),
                ) + 2

                if batch_bytes + record_bytes > max_batch_bytes:
                    break

                messages.append(record)
                batch_bytes += record_bytes

        return messages


    def acknowledge_message(
        self, recipient_id: str, message_id: str,
    ) -> bool:
        """Remove a pending message confirmed by its recipient.

        Args:
            recipient_id: Identifier of the receiving account.
            message_id: Identifier of the confirmed message.

        Returns:
            True if the pending message was removed.
        """
        with closing(self._connect()) as connection, connection:
            cursor = connection.execute(
                """
                DELETE FROM pending_messages
                WHERE recipient_id = ? AND message_id = ?
                """,
                (recipient_id, message_id),
            )

            return cursor.rowcount == 1
    def register_public_keys(
        self,
        user_id: str,
        exchange_key: str,
        signing_key: str,
    ) -> bool:
        """Register public keys without replacing an identity."""
        validate_identifier(user_id, "user ID")
        validate_public_key(exchange_key)
        validate_public_key(signing_key)

        created_at = datetime.now(timezone.utc).isoformat()

        with closing(self._connect()) as connection, connection:
            connection.execute(
                """
                INSERT INTO public_keys (
                    user_id, exchange_key, signing_key, created_at
                )
                VALUES (?, ?, ?, ?)
                ON CONFLICT(user_id) DO NOTHING
                """,
                (user_id, exchange_key, signing_key, created_at),
            )

            existing = connection.execute(
                """
                SELECT exchange_key, signing_key
                FROM public_keys
                WHERE user_id = ?
                """,
                (user_id,),
            ).fetchone()

            return (
                existing is not None
                and existing["exchange_key"] == exchange_key
                and existing["signing_key"] == signing_key
            )

    def get_public_keys(
        self,
        user_id: str,
    ) -> sqlite3.Row | None:
        """Retrieve an account's registered public keys."""
        validate_identifier(user_id, "user ID")

        with closing(self._connect()) as connection:
            return connection.execute(
                """
                SELECT user_id, exchange_key, signing_key, created_at
                FROM public_keys
                WHERE user_id = ?
                """,
                (user_id,),
            ).fetchone()
