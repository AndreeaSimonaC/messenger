"""Manage persistent Port2K user accounts using SQLite."""

import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

ROOT_DIR = Path(__file__).resolve().parents[1]
DATABASE_PATH = ROOT_DIR / "data" / "port2k.db"


class Database:
    """Manage database connections and persistent user accounts."""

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
        return connection

    def initialize(self) -> None:
        """Create the users table if it does not already exist."""
        with closing(self._connect()) as connection, connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    user_id TEXT PRIMARY KEY NOT NULL,
                    username TEXT COLLATE NOCASE UNIQUE NOT NULL,
                    display_name TEXT NOT NULL,
                    email TEXT COLLATE NOCASE UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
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
