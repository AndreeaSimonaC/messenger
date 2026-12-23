"""Manage user discovery and friendship requests."""

import re
import sqlite3

from server.database import BlockedContactError, Database
from server.session_registry import SessionRegistry
from shared.message_validation import validate_identifier


class ContactError(ValueError):
    """Represent an invalid contact operation."""


class ContactService:
    """Manage contact operations using persistent account storage."""

    def __init__(
        self, database: Database,
        sessions: SessionRegistry | None = None,
    ) -> None:
        """Initialize the contact service.

        Args:
            database: Shared account and friendship database.
            sessions: Optional shared authenticated session registry.
        """
        self._database = database
        self._sessions = (
            sessions if sessions is not None else SessionRegistry()
        )

    def search_user(
        self, user_id: str, username: str,
    ) -> dict[str, str]:
        """Find a user and determine the existing relationship.

        Args:
            user_id: Authenticated account identifier.
            username: Port2K username to search for.

        Returns:
            Public user profile and friendship status.

        Raises:
            ContactError: If the contact cannot be selected.
        """
        username = username.strip()

        if not re.fullmatch(r"[a-zA-Z0-9_]{3,32}", username):
            raise ContactError("Enter a valid Port2K ID.")

        user = self._database.get_user_by_username(username)

        if user is None:
            raise ContactError("Port2K ID not found.")

        if self._database.is_blocked_between(user_id, user["user_id"]):
            raise ContactError("Port2K ID not found.")

        if user["user_id"] == user_id:
            raise ContactError("You cannot add yourself.")

        friendship = self._database.get_friendship_between(
            user_id, user["user_id"],
        )

        relationship = (
            friendship["status"] if friendship is not None else "none"
        )

        return {
            "user_id": user["user_id"],
            "username": user["username"],
            "display_name": user["display_name"],
            "relationship": relationship,
        }

    def send_friend_request(
        self, sender_id: str, receiver_id: str,
    ) -> str:
        """Create a friendship request between two accounts.

        Args:
            sender_id: Authenticated sender account identifier.
            receiver_id: Requested contact account identifier.

        Returns:
            Identifier assigned to the friendship request.

        Raises:
            ContactError: If the request is invalid or duplicated.
            sqlite3.IntegrityError: If another constraint fails.
        """
        if sender_id == receiver_id:
            raise ContactError("You cannot add yourself.")

        if len(receiver_id) != 36:
            raise ContactError("Invalid contact identifier.")

        if self._database.get_user_by_id(receiver_id) is None:
            raise ContactError("Contact not found.")

        if self._database.is_blocked_between(sender_id, receiver_id):
            raise ContactError("Contact unavailable.")

        friendship = self._database.get_friendship_between(
            sender_id, receiver_id,
        )

        if friendship is not None:
            raise ContactError("A friendship relationship already exists.")

        try:
            return self._database.create_friend_request(
                sender_id, receiver_id,
            )
        except BlockedContactError as error:
            raise ContactError("Contact unavailable.") from error
        except sqlite3.IntegrityError as error:
            friendship = self._database.get_friendship_between(
                sender_id, receiver_id,
            )

            if friendship is not None:
                raise ContactError(
                    "A friendship relationship already exists."
                ) from error

            raise

    def get_pending_requests(
        self, user_id: str,
    ) -> list[dict[str, str]]:
        """Retrieve incoming friendship requests for an account.

        Args:
            user_id: Authenticated recipient account identifier.

        Returns:
            List of pending requests and public sender profiles.
        """
        requests = self._database.get_pending_requests(user_id)

        return [
            {
                "friendship_id": request["friendship_id"],
                "sender_id": request["sender_id"],
                "username": request["username"],
                "display_name": request["display_name"],
                "created_at": request["created_at"],
            }
            for request in requests
        ]

    def respond_to_request(
        self, user_id: str, friendship_id: str, accepted: bool,
    ) -> None:
        """Accept or decline an incoming friendship request.

        Args:
            user_id: Authenticated recipient account identifier.
            friendship_id: Identifier of the pending request.
            accepted: True to accept or False to decline.

        Raises:
            ContactError: If the request cannot be modified.
        """
        if len(friendship_id) != 36:
            raise ContactError("Invalid friendship identifier.")

        updated = self._database.respond_to_friend_request(
            friendship_id, user_id, accepted,
        )

        if not updated:
            raise ContactError("Pending friend request not found.")

    def get_friends(self, user_id: str) -> list[dict[str, str]]:
        """Retrieve accepted contacts for an authenticated account.

        Args:
            user_id: Permanent identifier of the current account.

        Returns:
            List of public profiles for accepted contacts.
        """
        friends = self._database.get_friends(user_id)

        return [
            {
                "friendship_id": friend["friendship_id"],
                "user_id": friend["user_id"],
                "username": friend["username"],
                "display_name": friend["display_name"],
            }
            for friend in friends
        ]

    def get_friends_with_presence(
        self, user_id: str,
    ) -> list[dict[str, str]]:
        """Retrieve accepted contacts with their public presence.

        Args:
            user_id: Permanent identifier of the current account.

        Returns:
            Public friend profiles containing presence information.
        """
        friends = [
            dict(friend) for friend in self._database.get_friends(user_id)
        ]

        for friend in friends:
            friend["status"] = self._get_public_status(
                friend["user_id"],
            )

            if friend["status"] == "Offline":
                friend["status_message"] = ""

        return friends

    def _get_public_status(self, user_id: str) -> str:
        """Determine the presence status visible to other users.

        Args:
            user_id: Permanent identifier of the contact.

        Returns:
            Public presence status, hiding invisible sessions.
        """
        user = self._sessions.get(user_id)

        if user is None:
            return "Offline"

        status = user.get("status")

        if status in ("Available", "Busy", "Away"):
            return status

        return "Offline"

    def remove_contact(self, user_id: str, friend_id: str) -> None:
        """Remove an accepted friendship.

        Args:
            user_id: Identifier of the authenticated account.
            friend_id: Identifier of the selected friend.

        Raises:
            ContactError: If the friendship cannot be removed.
        """
        if not self._database.remove_friend(user_id, friend_id):
            raise ContactError("Friendship not found.")

    def block_contact(self, user_id: str, blocked_id: str) -> None:
        """Prevent future interactions with an account.

        Args:
            user_id: Identifier of the authenticated account.
            blocked_id: Identifier of the account to block.

        Raises:
            ContactError: If the selected account is invalid.
        """
        if user_id == blocked_id:
            raise ContactError("You cannot block yourself.")

        if self._database.get_user_by_id(blocked_id) is None:
            raise ContactError("Contact not found.")

        self._database.block_user(user_id, blocked_id)

    def unblock_contact(self, user_id: str, blocked_id: str) -> None:
        """Remove a block created by the authenticated account.

        Args:
            user_id: Identifier of the authenticated account.
            blocked_id: Identifier of the blocked account.

        Raises:
            ContactError: If the block cannot be removed.
        """
        if not self._database.unblock_user(user_id, blocked_id):
            raise ContactError("Blocked contact not found.")

    def get_blocked_contacts(
        self, user_id: str,
    ) -> list[dict[str, str]]:
        """Retrieve the authenticated user's blocked contact list.

        Args:
            user_id: Identifier of the authenticated account.

        Returns:
            List of blocked accounts and public names.
        """
        return [
            dict(user)
            for user in self._database.get_blocked_users(user_id)
        ]

    def can_message(self, sender_id: str, recipient_id: str) -> bool:
        """Check whether two accounts can exchange messages.

        Args:
            sender_id: Account requesting message transmission.
            recipient_id: Intended recipient account.

        Returns:
            True if the accounts are accepted friends and unblocked.
        """
        if self._database.is_blocked_between(
            sender_id, recipient_id,
        ):
            return False

        friendship = self._database.get_friendship_between(
            sender_id, recipient_id,
        )

        return (
            friendship is not None
            and friendship["status"] == "accepted"
        )

    def queue_pending_message(self, message: dict[str, str]) -> bool:
        """Store a message awaiting recipient confirmation.

        Args:
            message: Validated outgoing message.

        Returns:
            True if the message was queued.
        """
        return self._database.queue_pending_message(message)

    def get_pending_messages(
        self, user_id: str,
    ) -> list[dict[str, str]]:
        """Retrieve messages awaiting delivery to an account.

        Args:
            user_id: Authenticated recipient identifier.

        Returns:
            Pending message records.
        """
        return self._database.get_pending_messages(user_id)

    def acknowledge_message(
        self, user_id: str, message_id: str,
    ) -> bool:
        """Confirm delivery of a pending message.

        Args:
            user_id: Authenticated recipient identifier.
            message_id: Identifier of the received message.

        Returns:
            True if the pending message was removed.
        """
        return self._database.acknowledge_message(
            user_id, message_id,
        )
    def register_public_keys(
        self,
        user_id: str,
        exchange_key: str,
        signing_key: str,
    ) -> None:
        """Register an authenticated account's public keys."""
        try:
            registered = self._database.register_public_keys(
                user_id, exchange_key, signing_key,
            )
        except ValueError as error:
            raise ContactError(str(error)) from error

        if not registered:
            raise ContactError("Public key identity mismatch.")

    def get_public_keys(
        self,
        user_id: str,
        contact_id: str,
    ) -> dict[str, str]:
        """Retrieve the public keys of an accepted contact."""
        try:
            validate_identifier(contact_id, "contact ID")
        except ValueError as error:
            raise ContactError(str(error)) from error

        if not self.can_message(user_id, contact_id):
            raise ContactError("Contact unavailable.")

        keys = self._database.get_public_keys(contact_id)

        if keys is None:
            raise ContactError("Contact has no registered keys.")

        return dict(keys)
