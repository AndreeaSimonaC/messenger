
"""Provide the Port2K sign-in window."""

from PySide6.QtCore import QSettings, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from client.gui.theme import create_logo


class LoginWindow(QMainWindow):
    """Display sign-in controls and account navigation.

    Signals:
        login_requested: Emit username, password and invisible mode.
        signup_requested: Request the account registration window.
        preview_requested: Request the buddy list preview.
    """

    login_requested = Signal(str, str, bool)
    signup_requested = Signal()
    preview_requested = Signal()

    def __init__(self) -> None:
        """Initialize the sign-in window and its controls."""
        super().__init__()
        self.setWindowTitle("Port2K Messenger")
        self.setFixedSize(330, 620)
        self._settings = QSettings("Port2K", "Port2K")
        self._build_ui()

    def _build_ui(self) -> None:
        """Create and arrange the sign-in widgets."""
        central = QWidget()
        layout = QVBoxLayout(central)
        layout.setContentsMargins(25, 16, 25, 16)
        layout.setSpacing(9)

        layout.addWidget(create_logo(265, 100))

        subtitle = QLabel("Welcome back, stranger.")
        subtitle.setObjectName("subtitle")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(subtitle)
        layout.addSpacing(12)

        self.username = QLineEdit()
        self.username.setPlaceholderText("Your Port2K ID")
        self.username.setMaxLength(32)

        self.password = QLineEdit()
        self.password.setPlaceholderText("Your password")
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.password.setMaxLength(128)

        layout.addWidget(QLabel("Port2K ID:"))
        layout.addWidget(self.username)
        layout.addWidget(QLabel("Password:"))
        layout.addWidget(self.password)

        self.remember_id = QCheckBox("Remember my ID")
        saved_id = self._settings.value("remembered_id", "", type=str)
        self.username.setText(saved_id)
        self.remember_id.setChecked(bool(saved_id))
        self.remember_id.toggled.connect(self._forget_id)

        self.invisible = QCheckBox("Sign in as invisible")

        layout.addWidget(self.remember_id)
        layout.addWidget(self.invisible)

        self.feedback = QLabel("")
        self.feedback.setObjectName("errorText")
        self.feedback.setWordWrap(True)
        layout.addWidget(self.feedback)

        sign_in = QPushButton("Sign In")
        sign_in.setObjectName("primaryButton")
        sign_in.clicked.connect(self._submit_login)
        self.password.returnPressed.connect(self._submit_login)
        layout.addWidget(sign_in)

        forgot = QPushButton("Forgot your password?")
        forgot.setObjectName("linkButton")
        forgot.clicked.connect(self._show_recovery_notice)
        layout.addWidget(forgot)

        separator = QFrame()
        separator.setObjectName("separator")
        separator.setFrameShape(QFrame.Shape.HLine)
        layout.addWidget(separator)

        new_user = QLabel("Don't have a Port2K ID?")
        new_user.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(new_user)

        signup = QPushButton("Create an account")
        signup.clicked.connect(self.signup_requested.emit)
        layout.addWidget(signup)

        preview = QPushButton("Preview Buddy List")
        preview.clicked.connect(self.preview_requested.emit)
        layout.addWidget(preview)

        layout.addStretch()

        self.setCentralWidget(central)
        self.statusBar().showMessage("Not connected")

        messenger_menu = self.menuBar().addMenu("Messenger")
        messenger_menu.addAction("Exit", self.close)

        help_menu = self.menuBar().addMenu("Help")
        help_menu.addAction("About Port2K", self._show_about)

    def _submit_login(self) -> None:
        """Validate sign-in fields and emit the login request."""
        username = self.username.text().strip()
        password = self.password.text()

        if not username or not password:
            self.feedback.setText("Enter your ID and password.")
            return

        self.feedback.clear()
        self.login_requested.emit(
            username, password, self.invisible.isChecked()
        )

    def _show_recovery_notice(self) -> None:
        """Explain that password recovery is not available yet."""
        QMessageBox.information(
            self, "Password Recovery",
            "Password recovery is not implemented yet.",
        )

    def _show_about(self) -> None:
        """Display information about the Port2K application."""
        QMessageBox.about(
            self, "About Port2K",
            "Port2K v0.1.1\n\n"
            "Welcome back, stranger.\n"
            "The internet grew up. We didn't have to.",
        )

    def clear_password(self) -> None:
        """Remove the password from the sign-in field."""
        self.password.clear()
        self.feedback.clear()
    def set_busy(self, busy: bool) -> None:
        """Enable or disable the sign-in form during network operations.

        Args:
            busy: Whether a network request is being processed.
        """
        self.centralWidget().setEnabled(not busy)

        message = "Signing in..." if busy else "Not connected"
        self.statusBar().showMessage(message)

    def remember_username(self, username: str) -> None:
        """Save the authenticated ID if the remember option is enabled.

        Args:
            username: Successfully authenticated account username.
        """
        if self.remember_id.isChecked():
            self._settings.setValue("remembered_id", username)
        else:
            self._settings.remove("remembered_id")

    def _forget_id(self, checked: bool) -> None:
        """Remove the remembered ID when the option is disabled.

        Args:
            checked: Current state of the remember checkbox.
        """
        if not checked:
            self._settings.remove("remembered_id")
