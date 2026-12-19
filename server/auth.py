"""Manage account registration and password authentication."""

import re
import sqlite3
import string

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from server.database import Database
from shared.avatar import AvatarError, validate_avatar

USERNAME_PATTERN = r"[a-zA-Z0-9_]{3,32}"
EMAIL_PATTERN = r"[^\s@]+@[^\s@]+\.[^\s@]+"

MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128


class AuthenticationError(ValueError):
    """Represent invalid account data or authentication failures."""


class AuthService:
    """Manage account registration and credential verification."""

    def __init__(self, database: Database) -> None:
        """Initialize the authentication service.

        Args:
            database: Database responsible for account storage.
        """
        self._database = database
        self._hasher = PasswordHasher(
            time_cost=2, memory_cost=19456, parallelism=1,
        )
        self._dummy_hash = self._hasher.hash("unused_dummy_password")

    def _validate_registration(
        self,
        username: str,
        display_name: str,
        email: str,
        password: str,
    ) -> None:
        """Validate account registration fields.

        Args:
            username: Requested account username.
            display_name: Requested public display name.
            email: Account email address.
            password: Account password.

        Raises:
            AuthenticationError: If any field is invalid.
        """
        if not re.fullmatch(USERNAME_PATTERN, username):
            raise AuthenticationError(
                "Username must contain 3-32 letters, digits or underscores."
            )

        if not 1 <= len(display_name) <= 64:
            raise AuthenticationError(
                "Display name must contain 1-64 characters."
            )

        if not display_name.isprintable():
            raise AuthenticationError("Invalid display name.")

        if (
            len(email) > 254
            or not email.isascii()
            or not email.isprintable()
            or not re.fullmatch(EMAIL_PATTERN, email)
        ):
            raise AuthenticationError("Invalid email address.")

        if not MIN_PASSWORD_LENGTH <= len(password) <= MAX_PASSWORD_LENGTH:
            raise AuthenticationError(
                "Password must contain 8-128 characters."
            )

        if not any(char.isalpha() for char in password):
            raise AuthenticationError("Password must contain a letter.")

        if not any(char.isdigit() for char in password):
            raise AuthenticationError("Password must contain a number.")

        if not any(char in string.punctuation for char in password):
            raise AuthenticationError("Password must " \
            "contain a special character.")


    def register(
        self,
        username: str,
        display_name: str,
        email: str,
        password: str,
    ) -> str:
        """Validate, hash and store a new user account.

        Args:
            username: Unique account username.
            display_name: Public display name.
            email: Unique email address.
            password: Plaintext password received for registration.

        Returns:
            Permanent identifier of the newly created account.

        Raises:
            AuthenticationError: If registration cannot be completed.
        """
        username = username.strip()
        display_name = display_name.strip()
        email = email.strip().lower()

        self._validate_registration(
            username, display_name, email, password,
        )

        password_hash = self._hasher.hash(password)

        try:
            return self._database.create_user(
                username, display_name, email, password_hash,
            )
        except sqlite3.IntegrityError as error:
            raise AuthenticationError(
                "Unable to register with the provided account details."
            ) from error

    def authenticate(
        self, username: str, password: str,
    ) -> dict[str, str]:
        """Verify account credentials and return public user data.

        Args:
            username: Username of the requested account.
            password: Password supplied by the user.

        Returns:
            Dictionary containing the ID, username and display name.

        Raises:
            AuthenticationError: If credentials are invalid.
        """
        username = username.strip()

        if (
            not re.fullmatch(USERNAME_PATTERN, username)
            or not 1 <= len(password) <= MAX_PASSWORD_LENGTH
        ):
            raise AuthenticationError("Invalid username or password.")

        user = self._database.get_user_by_username(username)

        password_hash = (
            user["password_hash"] if user is not None else self._dummy_hash
        )

        try:
            self._hasher.verify(password_hash, password)
        except (VerificationError, InvalidHashError) as error:
            raise AuthenticationError(
                "Invalid username or password."
            ) from error

        if user is None:
            raise AuthenticationError("Invalid username or password.")

        return {
            "user_id": user["user_id"],
            "username": user["username"],
            "display_name": user["display_name"],
        }

    def get_status_message(self, user_id: str) -> str:
        """Retrieve an account's saved personal status message.

        Args:
            user_id: Permanent identifier of the account.

        Returns:
            Saved personal status message.

        Raises:
            AuthenticationError: If the account does not exist.
        """
        user = self._database.get_user_by_id(user_id)

        if user is None:
            raise AuthenticationError("Account not found.")

        return user["status_message"]

    def set_status_message(self, user_id: str, message: str) -> str:
        """Validate and save an account's personal status message.

        Args:
            user_id: Permanent identifier of the account.
            message: Requested personal status message.

        Returns:
            Saved personal status message.

        Raises:
            AuthenticationError: If the update is invalid or fails.
        """
        if len(message) > 100 or any(
            ord(char) < 32 or 127 <= ord(char) <= 159
            for char in message
        ):
            raise AuthenticationError("Invalid personal status message.")

        message = message.strip()

        if not self._database.update_status_message(user_id, message):
            raise AuthenticationError("Account not found.")

        return message

    def get_profile(self, user_id: str) -> dict[str, str]:
        """Retrieve the public profile of an account.

        Args:
            user_id: Permanent identifier of the account.

        Returns:
            Public account information and avatar.

        Raises:
            AuthenticationError: If the account does not exist.
        """
        user = self._database.get_user_by_id(user_id)

        if user is None:
            raise AuthenticationError("Account not found.")

        return {
            "user_id": user["user_id"],
            "username": user["username"],
            "display_name": user["display_name"],
            "status_message": user["status_message"],
            "avatar": user["avatar"],
        }

    def update_profile(
        self, user_id: str, display_name: str, avatar: str,
    ) -> dict[str, str]:
        """Validate and update the public profile of an account.

        Args:
            user_id: Permanent identifier of the account.
            display_name: Requested public display name.
            avatar: Requested Base64 avatar or empty string.

        Returns:
            Updated public account profile.

        Raises:
            AuthenticationError: If the profile update is invalid.
        """
        display_name = display_name.strip()

        if not 1 <= len(display_name) <= 64:
            raise AuthenticationError(
                "Display name must contain 1-64 characters."
            )

        if not display_name.isprintable():
            raise AuthenticationError("Invalid display name.")

        try:
            avatar = validate_avatar(avatar)
        except AvatarError as error:
            raise AuthenticationError(str(error)) from error

        if not self._database.update_profile(
            user_id, display_name, avatar,
        ):
            raise AuthenticationError("Account not found.")

        return self.get_profile(user_id)
