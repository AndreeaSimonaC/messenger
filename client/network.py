"""Manage secure client TCP communication independently of the UI."""

import select
import socket
import ssl
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from cryptography.exceptions import InvalidTag

from client.encryption import derive_conversation_key
from client.identity_verification import identity_fingerprint
from client.key_store import KEYS_DIR, ClientIdentity, KeyStore
from client.message_crypto import (
    decrypt_image_message,
    decrypt_text_message,
    encrypt_image_message,
    encrypt_text_message,
)
from client.trust_store import ContactTrustStore, TrustStatus
from shared.avatar import MAX_ENCODED_LENGTH
from shared.encrypted_message import (
    ENCRYPTED_IMAGE_PREFIX,
    encrypted_content_prefix,
    validate_encrypted_message,
)
from shared.image_validation import read_image
from shared.key_validation import validate_public_key
from shared.message_validation import (
    validate_content,
    validate_identifier,
)
from shared.protocol import receive_message, send_message
from shared.tls import CERT_PATH, create_client_context

MAX_PENDING_EVENTS = 256
EVENT_READ_BATCH = 16


class RequestError(ValueError):
    """Represent a request rejected by the server."""


class MessengerClient:
    """Manage TLS requests and asynchronous server events.

    Attributes:
        client_id: Temporary client ID, or None if disconnected.
        user: Authenticated user profile, or None if signed out.
    """

    def __init__(
        self,
        cert_path: Path = CERT_PATH,
        keys_dir: Path = KEYS_DIR,
    ) -> None:
        """Initialize a disconnected client without an ID.

        Args:
            cert_path: Trusted server certificate path.
            keys_dir: Directory for storing client keys.
        """
        self._cert_path = cert_path
        self._keys_dir = keys_dir
        self.identity: ClientIdentity | None = None
        self._socket: socket.socket | None = None
        self.client_id: str | None = None
        self.user: dict[str, str] | None = None
        self._events: deque[dict[str, object]] = deque()

    def connect(self, host: str = "127.0.0.1", port: int = 5050) -> str:
        """Connect to the server and receive a temporary client ID.

        Args:
            host: Server hostname or IP address.
            port: Server TCP port.

        Returns:
            Temporary client identifier assigned by the server.

        Raises:
            RuntimeError: If the client is already connected.
            ValueError: If the server welcome message is invalid.
            OSError: If connection or communication fails.
            OverflowError: If the port is outside the valid range.
        """
        if self._socket is not None:
            raise RuntimeError("Already connected.")

        context = create_client_context(self._cert_path)
        connection = socket.create_connection((host, port), timeout=5)

        try:
            connection = context.wrap_socket(
                connection, server_hostname=host,
            )

            welcome = receive_message(connection)
            client_id = welcome.get("client_id")

            if (welcome.get("type") != "welcome"
                    or not isinstance(client_id, str)):
                raise ValueError("Invalid server welcome.")

        except (OSError, ValueError):
            connection.close()
            raise

        self._socket = connection
        self.client_id = client_id
        return client_id

    def ping(self) -> bool:
        """Send a ping request and check the server response.

        Returns:
            True if the server responds with pong, otherwise False.

        Raises:
            ConnectionError: If no active connection exists.
            OSError: If socket communication fails.
            ValueError: If the received message is invalid.
        """
        response = self._request({"type": "ping"}, "pong")
        return response.get("type") == "pong"

    def _request(
        self, message: dict[str, object], expected: str,
    ) -> dict[str, object]:
        """Send a request and validate the server response.

        Args:
            message: Request to send.
            expected: Expected successful response type.

        Returns:
            Validated server response.

        Raises:
            ConnectionError: If no active connection exists.
            RequestError: If the server rejects the request.
            ValueError: If the response is invalid.
            OSError: If communication fails.
        """
        if self._socket is None:
            raise ConnectionError("Not connected.")

        request_id = str(uuid4())
        request = {**message, "request_id": request_id}

        try:
            send_message(self._socket, request)
            response = receive_message(self._socket)

            while response.get("type") == "event":
                self._queue_event(response)
                response = receive_message(self._socket)
        except (OSError, ValueError):
            self._close()
            raise

        if response.get("request_id") != request_id:
            self._close()
            raise ValueError("Unexpected response ID.")

        if response.get("type") == "error":
            raise RequestError(str(response.get("message")))

        if response.get("type") != expected:
            self._close()
            raise ValueError("Unexpected server response.")

        return response

    def signup(
        self, username: str, display_name: str,
        email: str, password: str,
    ) -> str:
        """Request the creation of a new account.

        Args:
            username: Requested account username.
            display_name: Public display name.
            email: Account email address.
            password: Account password.

        Returns:
            Permanent identifier of the new account.
        """
        response = self._request({
            "type": "signup",
            "username": username,
            "display_name": display_name,
            "email": email,
            "password": password,
        }, "signup_success")

        user_id = response.get("user_id")

        if not isinstance(user_id, str):
            self._close()
            raise ValueError("Invalid account identifier.")

        return user_id

    def login(
        self, username: str, password: str, invisible: bool = False,
    ) -> dict[str, str]:
        """Authenticate and store the returned user profile.

        Args:
            username: Account username.
            password: Account password.
            invisible: Whether to request invisible presence.

        Returns:
            Authenticated user profile.
        """
        response = self._request({
            "type": "login",
            "username": username,
            "password": password,
            "invisible": invisible,
        }, "login_success")

        user = response.get("user")

        if not isinstance(user, dict):
            self._close()
            raise ValueError("Invalid user profile.")

        profile: dict[str, str] = {}

        for field in (
            "user_id", "username", "display_name", "status",
            "status_message", "avatar",
        ):
            value = user.get(field)

            if not isinstance(value, str):
                self._close()
                raise ValueError("Invalid user profile.")

            profile[field] = value

        if len(profile["avatar"]) > MAX_ENCODED_LENGTH:
            self._close()
            raise ValueError("Invalid user avatar.")

        self.user = profile
        return profile.copy()

    def register_public_keys(
        self, identity: ClientIdentity,
    ) -> None:
        """Register the current account's public keys."""
        if self.user is None:
            raise ConnectionError("Not signed in.")

        self._request({
            "type": "register_public_keys",
            **identity.public_keys(),
        }, "register_public_keys_success")

    def initialize_identity(self, password: str) -> None:
        """Load and register the authenticated account's identity."""
        if self.user is None:
            raise ConnectionError("Not signed in.")

        self.identity = None

        try:
            store = KeyStore(
                self.user["user_id"], self._keys_dir,
            )

            identity = store.load_or_create(
                password.encode("utf-8"),
            )
        except (OSError, ValueError) as error:
            raise RequestError(
                "Unable to unlock or create local identity keys.",
            ) from error

        self.register_public_keys(identity)
        self.identity = identity

    def get_public_keys(
        self, contact_id: str,
    ) -> dict[str, str]:
        """Retrieve and validate an accepted contact's public keys."""
        if self.user is None:
            raise ConnectionError("Not signed in.")

        validate_identifier(contact_id, "contact ID")

        response = self._request({
            "type": "get_public_keys",
            "contact_id": contact_id,
        }, "public_keys_success")

        keys = response.get("keys")

        try:
            if not isinstance(keys, dict):
                raise ValueError("Invalid public key response.")

            if keys.get("user_id") != contact_id:
                raise ValueError("Unexpected public key identity.")

            return {
                "user_id": contact_id,
                "exchange_key": validate_public_key(
                    keys.get("exchange_key"),
                ),
                "signing_key": validate_public_key(
                    keys.get("signing_key"),
                ),
            }
        except ValueError:
            self._close()
            raise

    def _trust_store(self) -> ContactTrustStore:
        """Return the authenticated account's local trust store."""
        if self.user is None or self.identity is None:
            raise ConnectionError("Identity is not initialized.")

        return ContactTrustStore(
            self.user["user_id"], self._keys_dir,
        )

    def get_local_fingerprint(self) -> str:
        """Return the authenticated account's identity fingerprint."""
        if self.user is None or self.identity is None:
            raise ConnectionError("Identity is not initialized.")

        return identity_fingerprint(
            self.user["user_id"],
            self.identity.public_keys(),
        )

    def get_contact_trust(
        self, contact_id: str,
    ) -> TrustStatus:
        """Retrieve and evaluate a contact's current identity."""
        store = self._trust_store()
        keys = self.get_public_keys(contact_id)

        return store.observe(contact_id, keys)

    def verify_contact_identity(
        self, contact_id: str, expected: str,
    ) -> bool:
        """Verify a contact using an independently known fingerprint."""
        store = self._trust_store()
        keys = self.get_public_keys(contact_id)

        return store.verify(contact_id, keys, expected)

    def derive_contact_key(self, contact_id: str) -> bytes:
        """Derive a conversation key after checking contact trust."""
        if self.user is None or self.identity is None:
            raise ConnectionError("Identity is not initialized.")

        store = self._trust_store()
        keys = self.get_public_keys(contact_id)

        store.require_usable(contact_id, keys)

        return derive_conversation_key(
            self.user["user_id"],
            self.identity,
            contact_id,
            keys,
        )


    def search_user(self, username: str) -> dict[str, str]:
        """Search for a user using a Port2K username.

        Args:
            username: Port2K username to search for.

        Returns:
            Public user profile and friendship status.

        Raises:
            RequestError: If the search is rejected.
            ValueError: If the returned profile is invalid.
            OSError: If communication fails.
        """
        response = self._request({
            "type": "search_user",
            "username": username,
        }, "search_user_success")

        user = response.get("user")

        if not isinstance(user, dict):
            self._close()
            raise ValueError("Invalid contact profile.")

        profile: dict[str, str] = {}

        for field in (
            "user_id", "username", "display_name", "relationship",
        ):
            value = user.get(field)

            if not isinstance(value, str):
                self._close()
                raise ValueError("Invalid contact profile.")

            profile[field] = value

        if profile["relationship"] not in (
            "none", "pending", "accepted", "declined",
        ):
            self._close()
            raise ValueError("Invalid friendship status.")

        return profile

    def add_contact(self, receiver_id: str) -> str:
        """Send a friendship request to another user.

        Args:
            receiver_id: Permanent identifier of the contact.

        Returns:
            Identifier of the created friendship request.

        Raises:
            RequestError: If the request is rejected.
            ValueError: If the returned identifier is invalid.
            OSError: If communication fails.
        """
        response = self._request({
            "type": "add_contact",
            "receiver_id": receiver_id,
        }, "add_contact_success")

        friendship_id = response.get("friendship_id")

        if not isinstance(friendship_id, str):
            self._close()
            raise ValueError("Invalid friendship identifier.")

        return friendship_id

    def get_friend_requests(self) -> list[dict[str, str]]:
        """Retrieve incoming friendship requests from the server.

        Returns:
            List of validated pending friendship requests.

        Raises:
            RequestError: If the operation is rejected.
            ValueError: If the returned requests are invalid.
            OSError: If communication fails.
        """
        response = self._request(
            {"type": "get_friend_requests"},
            "friend_requests_success",
        )

        requests = response.get("requests")

        if not isinstance(requests, list):
            self._close()
            raise ValueError("Invalid friendship requests.")

        profiles: list[dict[str, str]] = []

        for request in requests:
            if not isinstance(request, dict):
                self._close()
                raise ValueError("Invalid friendship request.")

            profile: dict[str, str] = {}

            for field in (
                "friendship_id", "sender_id", "username",
                "display_name", "created_at",
            ):
                value = request.get(field)

                if not isinstance(value, str):
                    self._close()
                    raise ValueError("Invalid friendship request.")

                profile[field] = value

            profiles.append(profile)

        return profiles

    def respond_friend_request(
        self, friendship_id: str, accepted: bool,
    ) -> None:
        """Accept or decline an incoming friendship request.

        Args:
            friendship_id: Identifier of the pending request.
            accepted: True to accept or False to decline.

        Raises:
            RequestError: If the response is rejected.
            ValueError: If the server response is invalid.
            OSError: If communication fails.
        """
        self._request({
            "type": "respond_friend_request",
            "friendship_id": friendship_id,
            "accepted": accepted,
        }, "respond_friend_request_success")

    def get_friends(self) -> list[dict[str, str]]:
        """Retrieve accepted contacts with public presence information.

        Returns:
            List of validated public contact profiles.

        Raises:
            RequestError: If the operation is rejected.
            ValueError: If the returned profiles are invalid.
            OSError: If communication fails.
        """
        response = self._request(
            {"type": "get_friends"}, "friends_success",
        )

        friends = response.get("friends")

        if not isinstance(friends, list):
            self._close()
            raise ValueError("Invalid friend list.")

        profiles: list[dict[str, str]] = []

        for friend in friends:
            if not isinstance(friend, dict):
                self._close()
                raise ValueError("Invalid friend profile.")

            profile: dict[str, str] = {}

            for field in (
                "friendship_id", "user_id",
                "username", "display_name", "status",
                "status_message", "avatar",
            ):
                value = friend.get(field)

                if not isinstance(value, str):
                    self._close()
                    raise ValueError("Invalid friend profile.")

                profile[field] = value

            if profile["status"] not in (
                "Available", "Busy", "Away", "Offline",
            ):
                self._close()
                raise ValueError("Invalid contact presence status.")

            if len(profile["avatar"]) > MAX_ENCODED_LENGTH:
                self._close()
                raise ValueError("Invalid contact avatar.")

            profiles.append(profile)

        return profiles

    def logout(self) -> None:
        """End the account session without closing the connection."""
        self._request({"type": "logout"}, "logout_success")
        self.user = None
        self.identity = None
        self._events.clear()

    def _close(self) -> None:
        """Close the socket and clear local connection data."""
        self._events.clear()

        try:
            if self._socket is not None:
                self._socket.close()
        finally:
            self._socket = None
            self.client_id = None
            self.user = None
            self.identity = None

    def disconnect(self) -> None:
        """Notify the server, close the socket and clear the ID."""
        if self._socket is None:
            return

        try:
            send_message(self._socket, {"type": "disconnect"})
        except OSError:
            pass
        finally:
            self._close()

    def set_status(self, status: str) -> str:
        """Update the authenticated account's presence status.

        Args:
            status: Requested presence status.

        Returns:
            Presence status confirmed by the server.

        Raises:
            RequestError: If the status update is rejected.
            ValueError: If the returned status is invalid.
            OSError: If communication fails.
        """
        response = self._request({
            "type": "set_status",
            "status": status,
        }, "status_success")

        updated_status = response.get("status")

        if (
            not isinstance(updated_status, str)
            or updated_status != status
            or updated_status not in (
                "Available", "Busy", "Away", "Invisible",
            )
            or self.user is None
        ):
            self._close()
            raise ValueError("Invalid presence response.")

        self.user["status"] = updated_status

        return updated_status

    def set_status_message(self, message: str) -> str:
        """Update the authenticated account's personal status message.

        Args:
            message: Requested personal status message.

        Returns:
            Personal status message confirmed by the server.

        Raises:
            RequestError: If the server rejects the update.
            ValueError: If the server response is invalid.
            OSError: If communication fails.
        """
        response = self._request({
            "type": "set_status_message",
            "status_message": message,
        }, "status_message_success")

        updated = response.get("status_message")

        if (
            not isinstance(updated, str)
            or updated != message.strip()
            or len(updated) > 100
            or self.user is None
        ):
            self._close()
            raise ValueError("Invalid personal status message response.")

        self.user["status_message"] = updated

        return updated

    def update_profile(
        self, display_name: str, avatar: str,
    ) -> dict[str, str]:
        """Update the authenticated account's public profile.

        Args:
            display_name: Requested public display name.
            avatar: Base64 avatar or an empty string.

        Returns:
            Updated authenticated user profile.

        Raises:
            RequestError: If the server rejects the update.
            ValueError: If the returned profile is invalid.
            OSError: If communication fails.
        """
        response = self._request({
            "type": "update_profile",
            "display_name": display_name,
            "avatar": avatar,
        }, "profile_success")

        profile = response.get("profile")

        if not isinstance(profile, dict) or self.user is None:
            self._close()
            raise ValueError("Invalid profile response.")

        updated: dict[str, str] = {}

        for field in (
            "user_id", "username", "display_name",
            "status_message", "avatar",
        ):
            value = profile.get(field)

            if not isinstance(value, str):
                self._close()
                raise ValueError("Invalid profile response.")

            updated[field] = value

        if (
            updated["user_id"] != self.user["user_id"]
            or updated["username"] != self.user["username"]
            or updated["display_name"] != display_name.strip()
            or len(updated["avatar"]) > MAX_ENCODED_LENGTH
        ):
            self._close()
            raise ValueError("Invalid profile response.")

        self.user.update(updated)

        return self.user.copy()

    def remove_contact(self, contact_id: str) -> None:
        """Remove an accepted friend from the current account.

        Args:
            contact_id: Permanent identifier of the selected friend.

        Raises:
            RequestError: If the server rejects the operation.
            ValueError: If the server response is invalid.
            OSError: If communication fails.
        """
        self._request({
            "type": "remove_contact",
            "contact_id": contact_id,
        }, "remove_contact_success")

    def block_contact(self, contact_id: str) -> None:
        """Block a contact through the Port2K server.

        Args:
            contact_id: Permanent identifier of the selected account.

        Raises:
            RequestError: If the server rejects the operation.
            ValueError: If the server response is invalid.
            OSError: If communication fails.
        """
        self._request({
            "type": "block_contact",
            "contact_id": contact_id,
        }, "block_contact_success")

    def unblock_contact(self, contact_id: str) -> None:
        """Remove a contact block through the Port2K server.

        Args:
            contact_id: Permanent identifier of the blocked account.

        Raises:
            RequestError: If the server rejects the operation.
            ValueError: If the server response is invalid.
            OSError: If communication fails.
        """
        self._request({
            "type": "unblock_contact",
            "contact_id": contact_id,
        }, "unblock_contact_success")

    def get_blocked_contacts(self) -> list[dict[str, str]]:
        """Retrieve the authenticated account's blocked contact list.

        Returns:
            List of validated blocked contact profiles.

        Raises:
            RequestError: If the server rejects the operation.
            ValueError: If the response contains invalid profiles.
            OSError: If communication fails.
        """
        response = self._request(
            {"type": "get_blocked_contacts"},
            "blocked_contacts_success",
        )

        contacts = response.get("contacts")

        if not isinstance(contacts, list):
            self._close()
            raise ValueError("Invalid blocked contact list.")

        profiles: list[dict[str, str]] = []

        for contact in contacts:
            if not isinstance(contact, dict):
                self._close()
                raise ValueError("Invalid blocked contact profile.")

            profile: dict[str, str] = {}

            for field in ("user_id", "username", "display_name"):
                value = contact.get(field)

                if not isinstance(value, str):
                    self._close()
                    raise ValueError("Invalid blocked contact profile.")

                profile[field] = value

            profiles.append(profile)

        return profiles

    def _decrypt_received_message(
        self, message: dict[str, str],
    ) -> dict[str, object]:
        """Decrypt an authenticated incoming text or image message."""
        if self.user is None:
            raise RequestError("Not signed in.")

        if message["recipient_id"] != self.user["user_id"]:
            raise ValueError("Unexpected message recipient.")

        try:
            key = self.derive_contact_key(message["sender_id"])

            prefix = encrypted_content_prefix(message["content"])

            if prefix == ENCRYPTED_IMAGE_PREFIX:
                return decrypt_image_message(key, message)

            return decrypt_text_message(key, message)

        except RequestError:
            raise
        except InvalidTag as error:
            raise RequestError(
                "Message authentication failed.",
            ) from error
        except ValueError as error:
            raise RequestError(str(error)) from error

    def _queue_event(self, message: dict[str, object]) -> None:
        """Validate and store an incoming asynchronous event.

        Args:
            message: Event received from the server.

        Raises:
            ValueError: If the event is invalid or the queue is full.
        """
        event = message.get("event")
        data = message.get("data")

        if (
            message.get("type") != "event"
            or not isinstance(event, str)
            or not event
            or not isinstance(data, dict)
            or "request_id" in message
        ):
            raise ValueError("Invalid server event.")

        if event == "message_received":
            validated = validate_encrypted_message(data)

            if (
                self.user is None
                or validated["recipient_id"] != self.user["user_id"]
            ):
                raise ValueError("Unexpected message recipient.")

            message = {**message, "data": validated}

        if len(self._events) >= MAX_PENDING_EVENTS:
            raise ValueError("Incoming event queue is full.")

        self._events.append(message)

    def poll_events(self) -> list[dict[str, object]]:
        """Collect queued events and any available server messages.

        Call this method from the same thread as request operations.

        Returns:
            List of received asynchronous events.

        Raises:
            ConnectionError: If the client is disconnected.
            ValueError: If an incoming event is invalid.
            OSError: If socket communication fails.
        """
        if self._socket is None:
            raise ConnectionError("Not connected.")

        try:
            for _ in range(EVENT_READ_BATCH):
                pending = (
                    isinstance(self._socket, ssl.SSLSocket)
                    and self._socket.pending() > 0
                )

                if not pending:
                    readable, _, _ = select.select(
                        [self._socket], [], [], 0,
                    )

                    if not readable:
                        break

                message = receive_message(self._socket)
                self._queue_event(message)

        except (OSError, ValueError):
            self._close()
            raise

        events = list(self._events)
        self._events.clear()

        for event in events:
            if event["event"] == "message_received":
                event["data"] = self._decrypt_received_message(
                    event["data"],
                )

        return events

    def _send_encrypted_message(
        self, encrypted: dict[str, str],
    ) -> None:
        """Send an encrypted message and verify the response."""
        response = self._request({
            "type": "send_message",
            "message_id": encrypted["message_id"],
            "recipient_id": encrypted["recipient_id"],
            "timestamp": encrypted["timestamp"],
            "content": encrypted["content"],
        }, "message_success")

        try:
            result = validate_encrypted_message(
                response.get("message"),
            )
        except ValueError:
            self._close()
            raise

        if result != encrypted:
            self._close()
            raise ValueError("Unexpected message metadata.")

    def send_message(
        self, recipient_id: str, content: str,
    ) -> dict[str, str]:
        """Encrypt and send a text message to a contact."""
        if self.user is None:
            raise RequestError("Not signed in.")

        try:
            validate_identifier(recipient_id, "recipient ID")
            validate_content(content)
        except ValueError as error:
            raise RequestError(str(error)) from error

        sender_id = self.user["user_id"]

        if sender_id == recipient_id:
            raise RequestError("You cannot message yourself.")

        message = {
            "message_id": str(uuid4()),
            "sender_id": sender_id,
            "recipient_id": recipient_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "content": content,
        }

        try:
            key = self.derive_contact_key(recipient_id)
            encrypted = encrypt_text_message(key, message)
        except RequestError:
            raise
        except ValueError as error:
            raise RequestError(str(error)) from error

        self._send_encrypted_message(encrypted)

        return message

    def send_image(
        self, recipient_id: str, path: Path,
    ) -> dict[str, object]:
        """Validate, encrypt and send an image to a contact."""
        if self.user is None:
            raise RequestError("Not signed in.")

        try:
            validate_identifier(recipient_id, "recipient ID")
        except ValueError as error:
            raise RequestError(str(error)) from error

        sender_id = self.user["user_id"]

        if sender_id == recipient_id:
            raise RequestError("You cannot message yourself.")

        try:
            content, _ = read_image(path)
        except OSError as error:
            raise RequestError("Unable to read image file.") from error
        except ValueError as error:
            raise RequestError(str(error)) from error

        message = {
            "message_id": str(uuid4()),
            "sender_id": sender_id,
            "recipient_id": recipient_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "content": content,
        }

        try:
            key = self.derive_contact_key(recipient_id)
            encrypted = encrypt_image_message(key, message)
        except RequestError:
            raise
        except ValueError as error:
            raise RequestError(str(error)) from error

        self._send_encrypted_message(encrypted)

        return message
    def get_pending_messages(self) -> list[dict[str, object]]:
        """Retrieve and decrypt messages awaiting delivery."""
        if self.user is None:
            raise ConnectionError("Not signed in.")

        response = self._request(
            {"type": "get_pending_messages"},
            "pending_messages_success",
        )

        messages = response.get("messages")

        if not isinstance(messages, list) or len(messages) > 32:
            self._close()
            raise ValueError("Invalid pending message list.")

        records: list[dict[str, str]] = []

        try:
            for message in messages:
                record = validate_encrypted_message(message)

                if record["recipient_id"] != self.user["user_id"]:
                    raise ValueError("Unexpected message recipient.")

                records.append(record)

        except ValueError:
            self._close()
            raise

        return [
            self._decrypt_received_message(record)
            for record in records
        ]

    def acknowledge_message(self, message_id: str) -> None:
        """Confirm successful local storage of a received message.

        Args:
            message_id: Identifier of the received message.
        """
        self._request({
            "type": "acknowledge_message",
            "message_id": message_id,
        }, "acknowledge_message_success")
