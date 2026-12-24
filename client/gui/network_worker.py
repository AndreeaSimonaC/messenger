"""Execute Port2K network operations outside the graphical thread."""

from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal, Slot

from client.network import MessengerClient, RequestError

HEARTBEAT_INTERVAL = 10000
EVENT_INTERVAL = 50


class NetworkWorker(QObject):
    """Handle account requests through a dedicated network client.

    Signals:
        login_succeeded: Emit the authenticated user profile.
        signup_succeeded: Emit the newly registered username.
        logout_succeeded: Notify the GUI that the session ended.
        search_succeeded: Emit the matching user profile.
        add_contact_succeeded: Confirm a friend request.
        friend_requests_received: Emit incoming friend requests.
        friend_request_responded: Confirm a friend request response.
        friends_received: Emit the current friend list.
        status_succeeded: Emit the confirmed presence status.
        status_message_succeeded: Emit the confirmed message.
        profile_succeeded: Emit the updated user profile.
        contact_operation_succeeded: Confirm a contact operation.
        blocked_contacts_received: Emit the blocked contact list.
        failed: Emit the failed operation and its error message.
        connection_lost: Notify the GUI of a lost connection.
        event_received: Emit an asynchronous server event.
    """

    login_succeeded = Signal(dict)
    signup_succeeded = Signal(str)
    logout_succeeded = Signal()
    search_succeeded = Signal(dict)
    add_contact_succeeded = Signal()
    friend_requests_received = Signal(list)
    friend_request_responded = Signal(str, bool)
    friends_received = Signal(list)
    status_succeeded = Signal(str)
    status_message_succeeded = Signal(str)
    profile_succeeded = Signal(dict)
    contact_operation_succeeded = Signal(str, str)
    blocked_contacts_received = Signal(list)
    failed = Signal(str, str)
    connection_lost = Signal()
    message_sent = Signal(dict)
    message_failed = Signal(str, str)
    event_received = Signal(dict)

    def __init__(self) -> None:
        """Initialize the worker and its network client."""
        super().__init__()
        self._client = MessengerClient()

        self._heartbeat = QTimer(self)
        self._heartbeat.setInterval(HEARTBEAT_INTERVAL)
        self._heartbeat.timeout.connect(self._check_connection)
        self._heartbeat.timeout.connect(self.refresh_pending_messages)

        self._event_timer = QTimer(self)
        self._event_timer.setInterval(EVENT_INTERVAL)
        self._event_timer.timeout.connect(self._poll_events)

    @Slot(str, str, bool)
    def login(self, username: str, password: str, invisible: bool) -> None:
        """Authenticate through the Port2K server.

        Args:
            username: Account username.
            password: Account password.
            invisible: Requested invisible presence.
        """
        try:
            self._client.connect()
            user = self._client.login(username, password, invisible)
            self._client.initialize_identity(password)
        except RequestError as error:
            self._client.disconnect()
            self.failed.emit("login", str(error))
            return
        except (OSError, ValueError):
            self._client.disconnect()
            self.failed.emit("login", "Unable to connect to the server.")
            return

        self._heartbeat.start()
        self._event_timer.start()
        self.login_succeeded.emit(user)
        self.refresh_pending_messages()
        self.refresh_friend_requests()
        self.refresh_friends()

    @Slot(dict)
    def signup(self, account: dict[str, str]) -> None:
        """Create an account through the Port2K server.

        Args:
            account: Validated account registration data.
        """
        try:
            self._client.connect()
            self._client.signup(**account)
        except RequestError as error:
            self.failed.emit("signup", str(error))
            return
        except (OSError, ValueError):
            self.failed.emit("signup", "Unable to contact the server.")
            return
        finally:
            self._client.disconnect()

        self.signup_succeeded.emit(account["username"])

    @Slot(str)
    def search_user(self, username: str) -> None:
        """Search for an account by username.

        Args:
            username: Requested Port2K username.
        """
        try:
            user = self._client.search_user(username)
        except RequestError as error:
            self.failed.emit("search_user", str(error))
            return
        except (OSError, ValueError):
            self._handle_connection_loss()
            return

        self.search_succeeded.emit(user)

    @Slot(str)
    def add_contact(self, receiver_id: str) -> None:
        """Send a friend request to another user.

        Args:
            receiver_id: Permanent identifier of the recipient.
        """
        try:
            self._client.add_contact(receiver_id)
        except RequestError as error:
            self.failed.emit("add_contact", str(error))
            return
        except (OSError, ValueError):
            self._handle_connection_loss()
            return

        self.add_contact_succeeded.emit()

    @Slot()
    def refresh_friend_requests(self) -> None:
        """Retrieve incoming friend requests for the current account."""
        if self._client.user is None:
            return

        try:
            requests = self._client.get_friend_requests()
        except RequestError as error:
            self.failed.emit("friend_requests", str(error))
            return
        except (OSError, ValueError):
            self._handle_connection_loss()
            return

        self.friend_requests_received.emit(requests)

    @Slot(str, bool)
    def respond_friend_request(self, friendship_id: str,
                               accepted: bool) -> None:
        """Accept or decline an incoming friend request.

        Args:
            friendship_id: Identifier of the friendship request.
            accepted: Whether the request should be accepted.
        """
        try:
            self._client.respond_friend_request(friendship_id, accepted)
        except RequestError as error:
            self.failed.emit("respond_friend_request", str(error))
            return
        except (OSError, ValueError):
            self._handle_connection_loss()
            return

        self.friend_request_responded.emit(friendship_id, accepted)
        self.refresh_friend_requests()

        if accepted:
            self.refresh_friends()

    @Slot()
    def refresh_friends(self) -> None:
        """Retrieve accepted friends and their presence statuses."""
        if self._client.user is None:
            return

        try:
            friends = self._client.get_friends()
        except RequestError as error:
            self.failed.emit("friends", str(error))
            return
        except (OSError, ValueError):
            self._handle_connection_loss()
            return

        self.friends_received.emit(friends)

    @Slot(str)
    def set_status(self, status: str) -> None:
        """Update the authenticated user's presence status.

        Args:
            status: Requested presence status.
        """
        try:
            confirmed = self._client.set_status(status)
        except RequestError as error:
            self.failed.emit("set_status", str(error))
            return
        except (OSError, ValueError):
            self._handle_connection_loss()
            return

        self.status_succeeded.emit(confirmed)

    def _handle_connection_loss(self) -> None:
        """Stop the heartbeat and report a lost connection."""
        self._heartbeat.stop()
        self._event_timer.stop()
        self._client.disconnect()
        self.connection_lost.emit()

    @Slot()
    def _check_connection(self) -> None:
        """Check server responsiveness and refresh contact data."""
        try:
            if self._client.ping():
                self.refresh_friend_requests()
                self.refresh_friends()
                return
        except (OSError, ValueError):
            pass

        self._handle_connection_loss()

    @Slot()
    def logout(self) -> None:
        """End the account session and disconnect from the server."""
        self._heartbeat.stop()
        self._event_timer.stop()

        try:
            if self._client.user is not None:
                self._client.logout()
        except (OSError, ValueError):
            pass
        finally:
            self._client.disconnect()

        self.logout_succeeded.emit()

    @Slot()
    def close(self) -> None:
        """Release connection resources before the thread terminates."""
        self._heartbeat.stop()
        self._event_timer.stop()
        self._client.disconnect()

    @Slot(str)
    def set_status_message(self, message: str) -> None:
        """Update the authenticated user's personal status message.

        Args:
            message: Requested personal status message.
        """
        try:
            confirmed = self._client.set_status_message(message)
        except RequestError as error:
            self.failed.emit("set_status_message", str(error))
            return
        except (OSError, ValueError):
            self._handle_connection_loss()
            return

        self.status_message_succeeded.emit(confirmed)

    @Slot(str, str)
    def update_profile(self, display_name: str, avatar: str) -> None:
        """Update the public profile through the Port2K server.

        Args:
            display_name: Requested public display name.
            avatar: Requested Base64 avatar.
        """
        try:
            profile = self._client.update_profile(
                display_name, avatar,
            )
        except RequestError as error:
            self.failed.emit("update_profile", str(error))
            return
        except (OSError, ValueError):
            self._handle_connection_loss()
            return

        self.profile_succeeded.emit(profile)

    @Slot(str, str)
    def manage_contact(self, operation: str, contact_id: str) -> None:
        """Perform a contact management operation.

        Args:
            operation: Requested remove, block or unblock operation.
            contact_id: Permanent identifier of the selected account.
        """
        try:
            if operation == "remove_contact":
                self._client.remove_contact(contact_id)

            elif operation == "block_contact":
                self._client.block_contact(contact_id)

            elif operation == "unblock_contact":
                self._client.unblock_contact(contact_id)

            else:
                raise RequestError("Unsupported contact operation.")

        except RequestError as error:
            self.failed.emit(operation, str(error))
            return
        except (OSError, ValueError):
            self._handle_connection_loss()
            return

        self.contact_operation_succeeded.emit(
            operation, contact_id,
        )

        self.refresh_friends()
        self.refresh_friend_requests()

        if operation in ("block_contact", "unblock_contact"):
            self.refresh_blocked_contacts()

    @Slot()
    def refresh_blocked_contacts(self) -> None:
        """Retrieve the authenticated account's blocked contacts."""
        if self._client.user is None:
            return

        try:
            contacts = self._client.get_blocked_contacts()
        except RequestError as error:
            self.failed.emit("blocked_contacts", str(error))
            return
        except (OSError, ValueError):
            self._handle_connection_loss()
            return

        self.blocked_contacts_received.emit(contacts)

    @Slot()
    def _poll_events(self) -> None:
        """Retrieve asynchronous server events and notify the GUI."""
        if self._client.user is None:
            self._event_timer.stop()
            return

        try:
            events = self._client.poll_events()
        except RequestError as error:
            self.failed.emit("history", str(error))
            return
        except (OSError, ValueError):
            self._handle_connection_loss()
            return

        for event in events:
            self.event_received.emit(event)

    @Slot(str, str)
    def send_message(self, recipient_id: str, content: str) -> None:
        """Send a text message through the network client.

        Args:
            recipient_id: Permanent identifier of the recipient.
            content: Message content.
        """
        if self._client.user is None:
            self.message_failed.emit(recipient_id, "Not signed in.")
            return

        try:
            message = self._client.send_message(recipient_id, content)
        except RequestError as error:
            self.message_failed.emit(recipient_id, str(error))
            return
        except (OSError, ValueError):
            self._handle_connection_loss()
            return

        self.message_sent.emit(message)

    @Slot(str, str)
    def send_image(self, recipient_id: str, path: str) -> None:
        """Send an image through the network client."""
        if self._client.user is None:
            self.message_failed.emit(recipient_id, "Not signed in.")
            return

        try:
            message = self._client.send_image(
                recipient_id, Path(path),
            )
        except RequestError as error:
            self.message_failed.emit(recipient_id, str(error))
            return
        except (OSError, ValueError):
            self._handle_connection_loss()
            return

        self.message_sent.emit(message)
    @Slot()
    def refresh_pending_messages(self) -> None:
        """Retrieve messages awaiting delivery."""
        if self._client.user is None:
            return

        try:
            messages = self._client.get_pending_messages()
        except RequestError as error:
            self.failed.emit("history", str(error))
            return
        except (OSError, ValueError):
            self._handle_connection_loss()
            return

        for message in messages:
            self.event_received.emit({
                "type": "event",
                "event": "message_received",
                "data": message,
                "pending": True,
            })

    @Slot(str)
    def acknowledge_message(self, message_id: str) -> None:
        """Confirm successful local storage of a message.

        Args:
            message_id: Identifier of the received message.
        """
        if self._client.user is None:
            return

        try:
            self._client.acknowledge_message(message_id)
        except RequestError as error:
            self.failed.emit("history", str(error))
        except (OSError, ValueError):
            self._handle_connection_loss()
