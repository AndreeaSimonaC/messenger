"""Start Port2K and coordinate graphical application windows."""

import sys

from PySide6.QtWidgets import QApplication, QMessageBox

from client.gui.buddy_list import BuddyListWindow
from client.gui.login_window import LoginWindow
from client.gui.signup_window import SignupWindow
from client.gui.theme import apply_theme


class ApplicationController:
    """Coordinate navigation between the Port2K windows."""

    def __init__(self) -> None:
        """Initialize application windows and connect signals."""
        self.login = LoginWindow()
        self.signup = SignupWindow()
        self.buddy_list = BuddyListWindow()

        self.login.signup_requested.connect(self.show_signup)
        self.login.preview_requested.connect(self.show_buddy_list)
        self.login.login_requested.connect(self.handle_login)

        self.signup.back_requested.connect(self.show_login)
        self.signup.signup_requested.connect(self.handle_signup)

        self.buddy_list.logout_requested.connect(self.show_login)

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
        """Display the unauthenticated buddy list preview."""
        self.login.clear_password()
        self.signup.clear_passwords()

        self.buddy_list.show()
        self.login.hide()
        self.signup.hide()

    def handle_login(self, username: str, password: str,
                     invisible: bool) -> None:
        """Handle a login request without authenticating yet.

        Args:
            username: Requested Port2K username.
            password: Entered password, not stored or transmitted.
            invisible: Requested invisible presence mode.
        """
        self.login.clear_password()
        QMessageBox.information(
            self.login, "Sign In",
            "The sign-in form is ready.\n\n"
            "Authentication will be connected in Phase 1.2.",
        )

    def handle_signup(self, account: dict) -> None:
        """Handle a validated registration request in preview mode.

        Args:
            account: Registration data, not persisted or transmitted.
        """
        self.signup.clear_passwords()
        QMessageBox.information(
            self.signup, "Registration",
            "Your registration form passed local validation.\n\n"
            "Account creation will be available in Phase 1.2.",
        )


def main() -> None:
    """Initialize Qt, apply the theme and start the event loop."""
    app = QApplication(sys.argv)
    app.setApplicationName("Port2K")
    app.setApplicationVersion("0.1.1")

    apply_theme(app)

    controller = ApplicationController()
    controller.show_login()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
