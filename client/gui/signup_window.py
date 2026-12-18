
"""Provide the Port2K account registration window."""

import re
import string

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QLabel,
    QLineEdit,
    QMainWindow,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from client.gui.theme import create_logo


class SignupWindow(QMainWindow):
    """Collect and validate new account information.

    Signals:
        signup_requested: Emit validated registration data.
        back_requested: Request a return to the sign-in window.
    """

    signup_requested = Signal(dict)
    back_requested = Signal()

    def __init__(self) -> None:
        """Initialize the registration window."""
        super().__init__()
        self.setWindowTitle("Join Port2K")
        self.setFixedSize(350, 600)
        self._build_ui()

    def _build_ui(self) -> None:
        """Create and arrange the registration form."""
        central = QWidget()
        layout = QVBoxLayout(central)
        layout.setContentsMargins(25, 16, 25, 16)
        layout.setSpacing(8)

        layout.addWidget(create_logo(230, 80))

        heading = QLabel("Get connected!")
        heading.setObjectName("heading")
        heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(heading)

        subtitle = QLabel("Your new online adventure starts here.")
        subtitle.setObjectName("subtitle")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(subtitle)
        layout.addSpacing(8)

        self.display_name = QLineEdit()
        self.display_name.setMaxLength(50)
        self.display_name.setPlaceholderText("Your display name")

        self.username = QLineEdit()
        self.username.setMaxLength(32)
        self.username.setPlaceholderText("Choose your Port2K ID")

        self.email = QLineEdit()
        self.email.setMaxLength(254)
        self.email.setPlaceholderText("name@example.com")

        self.password = QLineEdit()
        self.password.setMaxLength(128)
        self.password.setEchoMode(QLineEdit.EchoMode.Password)

        self.confirm_password = QLineEdit()
        self.confirm_password.setMaxLength(128)
        self.confirm_password.setEchoMode(QLineEdit.EchoMode.Password)

        fields = [
            ("Display name:", self.display_name),
            ("Port2K ID:", self.username),
            ("Email:", self.email),
            ("Password:", self.password),
            ("Confirm password:", self.confirm_password),
        ]

        for label, field in fields:
            layout.addWidget(QLabel(label))
            layout.addWidget(field)

        self.feedback = QLabel("")
        self.feedback.setObjectName("errorText")
        self.feedback.setWordWrap(True)
        layout.addWidget(self.feedback)

        register = QPushButton("Create Account")
        register.setObjectName("primaryButton")
        register.clicked.connect(self._submit_signup)
        layout.addWidget(register)

        back = QPushButton("Already a member? Sign in")
        back.setObjectName("linkButton")
        back.clicked.connect(self.back_requested.emit)
        layout.addWidget(back)

        layout.addStretch()
        self.setCentralWidget(central)
        self.statusBar().showMessage("Account Registration")

    def _validate(self) -> str:
        """Validate the registration fields.

        Returns:
            Error message, or an empty string if validation passes.
        """
        name = self.display_name.text().strip()
        username = self.username.text().strip()
        email = self.email.text().strip()
        password = self.password.text()
        confirmation = self.confirm_password.text()

        if not name:
            return "Enter a display name."

        if not re.fullmatch(r"[a-zA-Z0-9_]{3,32}", username):
            return "Use 3-32 letters, numbers or underscores for your ID."

        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            return "Enter a valid email address."

        if len(password) < 8:
            return "Use a password with at least 8 characters."

        if not any(char.isalpha() for char in password):
            return "Include at least one letter."

        if not any(char.isdigit() for char in password):
            return "Include at least one number."

        if not any(char in string.punctuation for char in password):
            return "Include at least one special character."

        if password != confirmation:
            return "Passwords do not match."

        return ""

    def _submit_signup(self) -> None:
        """Validate the form and emit the registration request."""
        error = self._validate()
        self.feedback.setText(error)

        if error:
            return

        self.signup_requested.emit({
            "display_name": self.display_name.text().strip(),
            "username": self.username.text().strip(),
            "email": self.email.text().strip(),
            "password": self.password.text(),
        })

    def clear_form(self) -> None:
        """Reset the registration form and its feedback."""
        for field in (
            self.display_name, self.username, self.email,
            self.password, self.confirm_password,
        ):
            field.clear()

        self.feedback.clear()

    def clear_passwords(self) -> None:
        """Remove both passwords from the registration form."""
        self.password.clear()
        self.confirm_password.clear()

    def set_busy(self, busy: bool) -> None:
        """Enable or disable the registration form during requests.

        Args:
            busy: Whether a registration request is being processed.
        """
        self.centralWidget().setEnabled(not busy)

        message = "Creating account..." if busy else "Account Registration"
        self.statusBar().showMessage(message)
