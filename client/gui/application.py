"""Start Port2K and coordinate graphical application windows."""

import sys

from PySide6.QtCore import QObject, QThread, Signal, Slot
from PySide6.QtWidgets import QApplication, QMessageBox

from client.gui.buddy_list import BuddyListWindow
from client.gui.login_window import LoginWindow
from client.gui.network_worker import NetworkWorker
from client.gui.signup_window import SignupWindow
from client.gui.theme import apply_theme


class ApplicationController(QObject):
    """Coordinate application windows and account operations."""

    login_requested = Signal(str, str, bool)
    signup_requested = Signal(dict)
    logout_requested = Signal()

    def __init__(self) -> None:
        """Initialize application windows and connect signals."""
        super().__init__()

        self.login = LoginWindow()
        self.signup = SignupWindow()
        self.buddy_list = BuddyListWindow()

        self._signed_in = False

        self.login.signup_requested.connect(self.show_signup)
        self.login.preview_requested.connect(self.show_preview)
        self.login.login_requested.connect(self.handle_login)

        self.signup.back_requested.connect(self.show_login)
        self.signup.signup_requested.connect(self.handle_signup)

        self.buddy_list.logout_requested.connect(self.handle_logout)

        self._thread = QThread(self)
        self._worker = NetworkWorker()
        self._worker.moveToThread(self._thread)

        self.login_requested.connect(self._worker.login)
        self.signup_requested.connect(self._worker.signup)
        self.logout_requested.connect(self._worker.logout)

        self._worker.login_succeeded.connect(self._login_success)
        self._worker.signup_succeeded.connect(self._signup_success)
        self._worker.logout_succeeded.connect(self._logout_success)
        self._worker.failed.connect(self._request_failed)
        self._worker.connection_lost.connect(self._connection_lost)

        self._thread.finished.connect(self._worker.close)
        self._thread.finished.connect(self._worker.deleteLater)

        self._thread.start()

    def show_login(self) -> None:
        """Display the login window and hide the other windows."""
        self.login.clear_password()
        self.signup.clear_form()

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
        self.logout_requested.emit()

    @Slot(dict)
    def _login_success(self, user: dict[str, str]) -> None:
        """Display the authenticated user's buddy list.

        Args:
            user: Authenticated user profile.
        """
        self._signed_in = True

        self.login.set_busy(False)
        self.login.remember_username(user["username"])

        self.buddy_list.set_profile(user)
        self.show_buddy_list()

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
        if operation == "login":
            self.login.set_busy(False)
            self.login.feedback.setText(message)

        elif operation == "signup":
            self.signup.set_busy(False)
            self.signup.feedback.setText(message)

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
