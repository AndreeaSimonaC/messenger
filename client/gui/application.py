"""Start Port2K and coordinate graphical application windows."""

import sys

from PySide6.QtCore import QObject, QThread, Signal, Slot
from PySide6.QtWidgets import QApplication, QMessageBox

from client.gui.add_contact_window import AddContactWindow
from client.gui.blocked_contacts_dialog import BlockedContactsDialog
from client.gui.buddy_list import BuddyListWindow
from client.gui.conversation_window import (
    ConversationWidget,
    ConversationWindow,
)
from client.gui.friend_requests_window import FriendRequestsWindow
from client.gui.history_window import HistoryWindow
from client.gui.login_window import LoginWindow
from client.gui.network_worker import NetworkWorker
from client.gui.profile_dialog import ProfileDialog
from client.gui.signup_window import SignupWindow
from client.gui.theme import apply_theme
from client.history import HistoryStore


class ApplicationController(QObject):
    """Coordinate application windows and account operations."""

    login_requested = Signal(str, str, bool)
    signup_requested = Signal(dict)
    logout_requested = Signal()
    search_user_requested = Signal(str)
    add_contact_requested = Signal(str)
    friend_requests_requested = Signal()
    friend_response_requested = Signal(str, bool)
    status_requested = Signal(str)
    status_message_requested = Signal(str)
    profile_requested = Signal(str, str)
    contact_operation_requested = Signal(str, str)
    blocked_contacts_requested = Signal()
    send_message_requested = Signal(str, str)
    send_image_requested = Signal(str, str)
    acknowledge_message_requested = Signal(str)

    def __init__(self) -> None:
        """Initialize application windows and connect signals."""
        super().__init__()

        self.login = LoginWindow()
        self.signup = SignupWindow()
        self.buddy_list = BuddyListWindow()
        self.edit_profile = ProfileDialog(self.buddy_list)
        self.blocked_dialog = BlockedContactsDialog(self.buddy_list)
        self._contact_pending = False
        self._profile: dict[str, str] | None = None
        self._history: HistoryStore | None = None
        self._history_window: HistoryWindow | None = None
        self._contacts: dict[str, dict[str, str]] = {}
        self._conversations: dict[str, ConversationWindow] = {}
        self.add_contact = AddContactWindow(self.buddy_list)
        self.friend_requests = FriendRequestsWindow(self.buddy_list)

        self._signed_in = False
        self._pending_requests: list[dict[str, str]] = []

        self.login.signup_requested.connect(self.show_signup)
        self.login.preview_requested.connect(self.show_preview)
        self.login.login_requested.connect(self.handle_login)

        self.signup.back_requested.connect(self.show_login)
        self.signup.signup_requested.connect(self.handle_signup)

        self.buddy_list.logout_requested.connect(self.handle_logout)
        self.buddy_list.history_requested.connect(self.open_history)
        self.buddy_list.conversation_requested.connect(
            self.open_conversation,
        )
        self.buddy_list.profile_requested.connect(self.show_profile)
        self.buddy_list.contact_operation_requested.connect(
            self.handle_contact_operation,
        )
        self.buddy_list.blocked_contacts_requested.connect(
            self.show_blocked_contacts,
        )

        self.blocked_dialog.refresh_requested.connect(
            self.blocked_contacts_requested.emit,
        )
        self.blocked_dialog.unblock_requested.connect(
            self.handle_unblock,
        )
        self.edit_profile.save_requested.connect(self.handle_profile)
        self.buddy_list.add_contact_requested.connect(self.show_add_contact)
        self.buddy_list.friend_requests_requested.connect(
            self.show_friend_requests,
        )
        self.buddy_list.status_change_requested.connect(self.handle_status)
        self.buddy_list.status_message_requested.connect(
            self.handle_status_message,
        )

        self.add_contact.search_requested.connect(
            self.search_user_requested.emit,
        )
        self.add_contact.add_requested.connect(
            self.add_contact_requested.emit,
        )

        self.friend_requests.refresh_requested.connect(
            self.friend_requests_requested.emit,
        )
        self.friend_requests.response_requested.connect(
            self.friend_response_requested.emit,
        )

        self._thread = QThread(self)
        self._worker = NetworkWorker()
        self._worker.moveToThread(self._thread)

        self.login_requested.connect(self._worker.login)
        self.signup_requested.connect(self._worker.signup)
        self.logout_requested.connect(self._worker.logout)
        self.send_message_requested.connect(self._worker.send_message)
        self.send_image_requested.connect(self._worker.send_image)
        self.acknowledge_message_requested.connect(
            self._worker.acknowledge_message,
        )

        self.search_user_requested.connect(self._worker.search_user)
        self.add_contact_requested.connect(self._worker.add_contact)
        self.friend_requests_requested.connect(
            self._worker.refresh_friend_requests,
        )
        self.friend_response_requested.connect(
            self._worker.respond_friend_request,
        )
        self.status_requested.connect(self._worker.set_status)
        self.profile_requested.connect(self._worker.update_profile)
        self.contact_operation_requested.connect(
            self._worker.manage_contact,
        )
        self.blocked_contacts_requested.connect(
            self._worker.refresh_blocked_contacts,
        )
        self.status_message_requested.connect(
            self._worker.set_status_message,
        )

        self._worker.login_succeeded.connect(self._login_success)
        self._worker.signup_succeeded.connect(self._signup_success)
        self._worker.logout_succeeded.connect(self._logout_success)
        self._worker.search_succeeded.connect(self._search_success)
        self._worker.add_contact_succeeded.connect(
            self._add_contact_success,
        )
        self._worker.friend_requests_received.connect(
            self._update_friend_requests,
        )
        self._worker.friend_request_responded.connect(
            self._friend_response_success,
        )
        self._worker.friends_received.connect(self._update_friends)
        self._worker.status_succeeded.connect(self._status_success)
        self._worker.profile_succeeded.connect(self._profile_success)
        self._worker.contact_operation_succeeded.connect(
            self._contact_operation_success,
        )
        self._worker.blocked_contacts_received.connect(
            self._update_blocked_contacts,
        )
        self._worker.status_message_succeeded.connect(
            self._status_message_success,
        )
        self._worker.failed.connect(self._request_failed)
        self._worker.message_sent.connect(self._message_sent)
        self._worker.message_failed.connect(self._message_failed)
        self._worker.event_received.connect(self._receive_event)
        self._worker.connection_lost.connect(self._connection_lost)

        self._thread.finished.connect(self._worker.close)
        self._thread.finished.connect(self._worker.deleteLater)

        self._thread.start()

    def show_login(self) -> None:
        """Display the login window and hide the other windows."""
        self.login.clear_password()
        self.signup.clear_form()

        self.add_contact.reset()
        self.add_contact.reject()
        self.friend_requests.reset()
        self.friend_requests.reject()

        self._clear_conversations()
        self._profile = None
        self._history = None
        self.edit_profile.set_busy(False)
        self.edit_profile.reject()

        self._contact_pending = False
        self.blocked_dialog.reset()
        self.blocked_dialog.reject()

        self._pending_requests.clear()
        self.buddy_list.set_request_count(0)
        self.buddy_list.clear_friends()
        self.buddy_list.reset_status()

        self.login.show()
        self.signup.hide()
        self.buddy_list.hide()

    def show_signup(self) -> None:
        """Display the account registration window."""
        self.login.clear_password()
        self.signup.clear_form()

        self.signup.show()
        self.login.hide()
        self.buddy_list.hide()

    def show_buddy_list(self) -> None:
        """Display the buddy list and hide authentication windows."""
        self.login.clear_password()
        self.signup.clear_passwords()

        self.buddy_list.show()
        self.login.hide()
        self.signup.hide()

    def show_preview(self) -> None:
        """Display the unauthenticated buddy list preview."""
        self.buddy_list.show_preview()
        self.show_buddy_list()

    @Slot()
    def show_add_contact(self) -> None:
        """Display the contact search dialog."""
        if not self._signed_in:
            QMessageBox.information(
                self.buddy_list, "Add a Contact",
                "Sign in to find and add your friends.",
            )
            return

        if self.add_contact.isVisible():
            return

        self.add_contact.reset()
        self.add_contact.open()

    @Slot()
    def show_friend_requests(self) -> None:
        """Display incoming friend requests."""
        if not self._signed_in:
            QMessageBox.information(
                self.buddy_list, "Friend Requests",
                "Sign in to view your friend requests.",
            )
            return

        if self.friend_requests.isVisible():
            return

        self.friend_requests.reset()
        self.friend_requests.set_requests(self._pending_requests)
        self.friend_requests.open()
        self.friend_requests_requested.emit()

    @Slot()
    def show_blocked_contacts(self) -> None:
        """Display the authenticated user's blocked contact list."""
        if not self._signed_in:
            return

        if self.blocked_dialog.isVisible():
            return

        self.blocked_dialog.reset()
        self.blocked_dialog.set_busy(True)
        self.blocked_dialog.open()
        self.blocked_contacts_requested.emit()

    @Slot(str, str)
    def handle_contact_operation(
        self, operation: str, contact_id: str,
    ) -> None:
        """Forward a contact operation to the network worker.

        Args:
            operation: Requested contact management operation.
            contact_id: Permanent identifier of the selected account.
        """
        if not self._signed_in:
            return

        if self._contact_pending:
            if self.blocked_dialog.isVisible():
                self.blocked_dialog.show_error(
                    "Another contact operation is pending.",
                )
            return

        self._contact_pending = True
        self.contact_operation_requested.emit(
            operation, contact_id,
        )

    @Slot(str)
    def handle_unblock(self, contact_id: str) -> None:
        """Forward an unblock request to the network worker.

        Args:
            contact_id: Permanent identifier of the blocked account.
        """
        self.handle_contact_operation("unblock_contact", contact_id)

    @Slot()
    def show_profile(self) -> None:
        """Display the authenticated user's profile editor."""
        if not self._signed_in or self._profile is None:
            return

        if self.edit_profile.isVisible():
            return

        self.edit_profile.load_profile(self._profile)
        self.edit_profile.open()

    @Slot(str, str)
    def handle_profile(self, display_name: str, avatar: str) -> None:
        """Forward a public profile update to the network worker.

        Args:
            display_name: Requested public display name.
            avatar: Requested Base64 avatar.
        """
        if self._signed_in:
            self.profile_requested.emit(display_name, avatar)

    def handle_login(self, username: str, password: str,
                     invisible: bool) -> None:
        """Forward a login request to the network worker.

        Args:
            username: Requested Port2K username.
            password: Entered account password.
            invisible: Requested invisible presence mode.
        """
        self.login.clear_password()
        self.login.set_busy(True)

        self.login_requested.emit(username, password, invisible)

    def handle_signup(self, account: dict[str, str]) -> None:
        """Forward a registration request to the network worker.

        Args:
            account: Validated account registration data.
        """
        self.signup.clear_passwords()
        self.signup.set_busy(True)

        self.signup_requested.emit(account)

    def handle_logout(self) -> None:
        """End the current session or close the buddy list preview."""
        if not self._signed_in:
            self.show_login()
            return

        self.buddy_list.setEnabled(False)
        self._clear_conversations()
        self.logout_requested.emit()

    @Slot(str)
    def handle_status(self, status: str) -> None:
        """Forward a presence update to the network worker.

        Args:
            status: Requested presence status.
        """
        if self._signed_in:
            self.status_requested.emit(status)

    @Slot(str)
    def handle_status_message(self, message: str) -> None:
        """Forward a personal status message to the network worker.

        Args:
            message: Requested personal status message.
        """
        if self._signed_in:
            self.status_message_requested.emit(message)

    @Slot(dict)
    def _login_success(self, user: dict[str, str]) -> None:
        """Display the authenticated user's buddy list.

        Args:
            user: Authenticated user profile.
        """
        self._signed_in = True
        self._profile = user.copy()

        try:
            self._history = HistoryStore(user["user_id"])
        except (OSError, ValueError):
            self._history = None

        self.login.set_busy(False)
        self.login.remember_username(user["username"])

        self.buddy_list.set_profile(user)
        self.show_buddy_list()

        if self._history is None:
            QMessageBox.warning(
                self.buddy_list,
                "Message History",
                "Local message history could not be loaded. "
                "Messaging remains available, but history is disabled.",
            )

    @Slot(str)
    def _signup_success(self, username: str) -> None:
        """Return to the login form after successful registration.

        Args:
            username: Newly registered account username.
        """
        self.signup.set_busy(False)
        self.show_login()
        self.login.username.setText(username)

        QMessageBox.information(
            self.login, "Welcome to Port2K",
            "Your account has been created successfully!\n\n"
            "You can now sign in.",
        )

    @Slot(dict)
    def _search_success(self, user: dict[str, str]) -> None:
        """Display the account found by the server.

        Args:
            user: Matching public user profile.
        """
        if self._signed_in:
            self.add_contact.show_result(user)

    @Slot()
    def _add_contact_success(self) -> None:
        """Confirm that a friend request was sent."""
        if self._signed_in:
            self.add_contact.show_request_sent()

    @Slot(list)
    def _update_friend_requests(
        self, requests: list[dict[str, str]],
    ) -> None:
        """Update incoming requests and their notification count.

        Args:
            requests: Current incoming friend requests.
        """
        if not self._signed_in:
            return

        self._pending_requests = requests
        self.buddy_list.set_request_count(len(requests))
        self.friend_requests.set_requests(requests)

    @Slot(str, bool)
    def _friend_response_success(self, friendship_id: str,
                                 accepted: bool) -> None:
        """Update the interface after responding to a request.

        Args:
            friendship_id: Identifier of the processed request.
            accepted: Whether the request was accepted.
        """
        if not self._signed_in:
            return

        requests = [
            request for request in self._pending_requests
            if request["friendship_id"] != friendship_id
        ]

        self._update_friend_requests(requests)
        self.friend_requests.show_response(accepted)

    @Slot(list)
    def _update_friends(self, friends: list[dict[str, str]]) -> None:
        """Display accepted friends and their presence statuses.

        Args:
            friends: Current friend list received from the server.
        """
        if self._signed_in:
            self.buddy_list.set_friends(friends)
            self._contacts = {
                friend["user_id"]: friend.copy()
                for friend in friends
            }

            for contact_id, window in self._conversations.items():
                contact = self._contacts.get(contact_id)

                if contact is not None:
                    window.conversation.update_contact(contact)

    @Slot(str)
    def _status_success(self, status: str) -> None:
        """Display the presence status confirmed by the server.

        Args:
            status: Confirmed presence status.
        """
        if self._signed_in:
            self.buddy_list.set_confirmed_status(status)

    @Slot(str)
    def _status_message_success(self, message: str) -> None:
        """Display the personal message confirmed by the server.

        Args:
            message: Confirmed personal status message.
        """
        if self._signed_in:
            self.buddy_list.set_confirmed_message(message)

    @Slot(str, str)
    def _contact_operation_success(
        self, operation: str, contact_id: str,
    ) -> None:
        """Confirm a completed contact management operation.

        Args:
            operation: Completed contact operation.
            contact_id: Identifier of the affected account.
        """
        if not self._signed_in:
            return

        self._contact_pending = False

        messages = {
            "remove_contact": "Contact removed.",
            "block_contact": "Contact blocked.",
            "unblock_contact": "Contact unblocked.",
        }

        self.buddy_list.statusBar().showMessage(
            messages.get(operation, "Contact updated."), 3000,
        )

    @Slot(list)
    def _update_blocked_contacts(
        self, contacts: list[dict[str, str]],
    ) -> None:
        """Display the blocked contact list returned by the server.

        Args:
            contacts: Current blocked account profiles.
        """
        if self._signed_in:
            self.blocked_dialog.set_contacts(contacts)

    @Slot(dict)
    def _profile_success(self, user: dict[str, str]) -> None:
        """Display the public profile confirmed by the server.

        Args:
            user: Updated authenticated user profile.
        """
        if not self._signed_in:
            return

        self._profile = user.copy()
        self.buddy_list.update_profile_display(user)

        for window in self._conversations.values():
            window.conversation.update_own_profile(user)

        self.edit_profile.set_busy(False)
        self.edit_profile.accept()

        self.buddy_list.statusBar().showMessage(
            "Profile updated successfully.", 3000,
        )

    @Slot()
    def _logout_success(self) -> None:
        """Return to the login window after signing out."""
        if not self._signed_in:
            return

        self._signed_in = False
        self.buddy_list.setEnabled(True)
        self.show_login()

    @Slot()
    def _connection_lost(self) -> None:
        """Return to the sign-in window after connection loss."""
        if not self._signed_in:
            return

        self._logout_success()
        self.login.feedback.setText(
            "Connection lost. Please sign in again."
        )

    @Slot(str, str)
    def _request_failed(self, operation: str, message: str) -> None:
        """Display a network or authentication error.

        Args:
            operation: Failed account operation.
            message: Error message to display.
        """
        if operation == "history":
            self.buddy_list.statusBar().showMessage(message, 5000)
            return

        if operation == "login":
            self.login.set_busy(False)
            self.login.feedback.setText(message)

        elif operation == "signup":
            self.signup.set_busy(False)
            self.signup.feedback.setText(message)

        elif operation in ("search_user", "add_contact"):
            if self._signed_in:
                self.add_contact.show_error(message)

        elif operation == "friend_requests":
            if self._signed_in:
                self.friend_requests.show_refresh_error(message)

        elif operation == "respond_friend_request":
            if self._signed_in:
                self.friend_requests.show_error(message)
                self.friend_requests_requested.emit()

        elif operation == "friends":
            if self._signed_in:
                self.buddy_list.statusBar().showMessage(
                    f"Unable to refresh contacts: {message}", 5000,
                )

        elif operation == "set_status":
            if self._signed_in:
                self.buddy_list.show_status_error(message)

        elif operation == "set_status_message":
            if self._signed_in:
                self.buddy_list.show_status_message_error(message)

        elif operation == "update_profile":
            if self._signed_in:
                self.edit_profile.show_error(message)

        elif operation in (
            "remove_contact", "block_contact", "unblock_contact",
        ):
            self._contact_pending = False

            if self._signed_in:
                if operation == "unblock_contact":
                    self.blocked_dialog.show_error(message)
                else:
                    self.buddy_list.statusBar().showMessage(message)

        elif operation == "blocked_contacts":
            if self._signed_in:
                self.blocked_dialog.show_error(message)

    def _get_conversation(
        self, contact_id: str,
    ) -> ConversationWindow | None:
        """Find or create a conversation for one contact.

        Args:
            contact_id: Permanent identifier of the contact.

        Returns:
            Conversation window or None when signed out.
        """
        if not self._signed_in or self._profile is None:
            return None

        if not self.buddy_list.isEnabled():
            return None

        window = self._conversations.get(contact_id)

        if window is not None:
            return window

        contact = self._contacts.get(contact_id, {
            "user_id": contact_id,
            "username": contact_id,
            "display_name": contact_id,
            "status": "Offline",
        })

        conversation = ConversationWidget(self._profile, contact)

        if self._history is not None:
            for message in self._history.load_conversation(contact_id):
                conversation.append_message(message)

        conversation.history_requested.connect(self.open_history)
        conversation.send_requested.connect(
            self.send_message_requested.emit,
        )
        conversation.send_image_requested.connect(
            self.send_image_requested.emit,
        )
        window = ConversationWindow(conversation, self.buddy_list)
        self._conversations[contact_id] = window

        return window

    @Slot(str)
    def open_conversation(self, contact_id: str) -> None:
        """Open or restore a conversation window.

        Args:
            contact_id: Permanent identifier of the selected contact.
        """
        if contact_id not in self._contacts:
            return

        window = self._get_conversation(contact_id)

        if window is not None:
            self.buddy_list.update_unread(contact_id, clear=True)
            if window.isMinimized():
                window.showNormal()
            else:
                window.show()

            window.raise_()
            window.activateWindow()

    @Slot(dict)
    def _receive_event(self, event: dict) -> None:
        """Display an incoming text message.

        Args:
            event: Validated asynchronous server event.
        """
        if event.get("event") != "message_received":
            return

        message = event.get("data")

        if not isinstance(message, dict):
            return

        saved = self._save_message(message)

        if saved is not None:
            self.acknowledge_message_requested.emit(
                message["message_id"],
            )

        if saved is False:
            return

        if not self._signed_in or not self.buddy_list.isEnabled():
            return

        sender_id = message["sender_id"]
        window = self._conversations.get(sender_id)

        if event.get("pending") and saved is True:
            if window is None or not window.isVisible():
                if window is not None:
                    window.conversation.append_message(message)

                self.buddy_list.update_unread(sender_id)
                return

        window = self._get_conversation(sender_id)

        if window is not None:
            window.conversation.append_message(message)
            window.show()

    @Slot(dict)
    def _message_sent(self, message: dict[str, object]) -> None:
        """Display a message accepted by the server.

        Args:
            message: Validated outgoing message.
        """
        self._save_message(message)

        window = self._conversations.get(message["recipient_id"])

        if self._signed_in and window is not None:
            window.conversation.show_sent_message(message)

    @Slot(str, str)
    def _message_failed(self, recipient_id: str, error: str) -> None:
        """Display a message transmission error.

        Args:
            recipient_id: Intended message recipient.
            error: Error returned by the messaging service.
        """
        window = self._conversations.get(recipient_id)

        if window is not None:
            window.conversation.show_send_error(error)

    def _save_message(
        self, message: dict[str, object],
    ) -> bool | None:
        """Save a sent or received message to local history.

        Args:
            message: Validated message record.

        Returns:
            True if saved, False if already stored, None on failure.
        """
        if not self._signed_in or self._history is None:
            return None

        try:
            saved = self._history.append(message)
        except (OSError, ValueError):
            self.buddy_list.statusBar().showMessage(
                "Message history could not be saved.", 10000,
            )
            return None

        if (
            self._history_window is not None
            and self._history_window.isVisible()
        ):
            self._history_window.refresh()

        return saved

    @Slot()
    @Slot(str)
    def open_history(self, contact_id: str = "") -> None:
        """Open the authenticated account's message history.

        Args:
            contact_id: Optional conversation to select.
        """
        if not self._signed_in or self._profile is None:
            return

        if self._history is None:
            QMessageBox.warning(
                self.buddy_list,
                "Message History",
                "Local message history is unavailable.",
            )
            return

        if self._history_window is None:
            self._history_window = HistoryWindow(
                self._history, self._profile, self.buddy_list,
            )

        self._history_window.refresh(self._contacts, contact_id)
        self._history_window.showNormal()
        self._history_window.raise_()
        self._history_window.activateWindow()

    def _clear_conversations(self) -> None:
        """Close conversations and discard session-local messages."""
        if self._history_window is not None:
            self._history_window.close()
            self._history_window.deleteLater()
            self._history_window = None

        for window in self._conversations.values():
            window.close()
            window.deleteLater()

        self._conversations.clear()
        self._contacts.clear()

    @Slot()
    def shutdown(self) -> None:
        """Stop the network thread before application termination."""
        self._thread.quit()
        self._thread.wait()


def main() -> None:
    """Initialize Qt, apply the theme and start the event loop."""
    app = QApplication(sys.argv)
    app.setApplicationName("Port2K")
    app.setApplicationVersion("0.1.1")

    apply_theme(app)

    controller = ApplicationController()
    app.aboutToQuit.connect(controller.shutdown)
    controller.show_login()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
