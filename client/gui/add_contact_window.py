"""Provide the Port2K contact discovery dialog."""

import re

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class AddContactWindow(QDialog):
    """Allow users to search for contacts and send requests.

    Signals:
        search_requested: Emit the requested Port2K username.
        add_requested: Emit the selected contact identifier.
    """

    search_requested = Signal(str)
    add_requested = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        """Initialize the contact discovery dialog.

        Args:
            parent: Optional parent window.
        """
        super().__init__(parent)

        self._receiver_id = ""
        self._busy = False

        self.setWindowTitle("Add a Contact - Port2K")
        self.setFixedWidth(350)
        self.setModal(True)

        self._build_ui()

    def _build_ui(self) -> None:
        """Create and arrange the contact discovery widgets."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(10)

        heading = QLabel("Find your friends!")
        heading.setObjectName("heading")
        heading.setAlignment(Qt.AlignmentFlag.AlignCenter)

        subtitle = QLabel("Enter their Port2K ID.")
        subtitle.setObjectName("subtitle")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addWidget(heading)
        layout.addWidget(subtitle)
        layout.addSpacing(8)

        self.username = QLineEdit()
        self.username.setPlaceholderText("Port2K ID")
        self.username.setMaxLength(32)
        self.username.setClearButtonEnabled(True)
        self.username.textChanged.connect(self._selection_changed)

        self.search_button = QPushButton("Search")
        self.search_button.clicked.connect(self._submit_search)
        self.username.returnPressed.connect(self._submit_search)

        search_layout = QHBoxLayout()
        search_layout.addWidget(self.username, 1)
        search_layout.addWidget(self.search_button)

        layout.addWidget(QLabel("Port2K ID:"))
        layout.addLayout(search_layout)

        result = QFrame()
        result.setObjectName("contactResult")
        result.setFrameShape(QFrame.Shape.StyledPanel)

        result_layout = QVBoxLayout(result)
        result_layout.setContentsMargins(12, 12, 12, 12)

        self.display_name = QLabel("No contact selected")
        self.display_name.setObjectName("profileName")
        self.display_name.setTextFormat(Qt.TextFormat.PlainText)

        self.contact_id = QLabel("")
        self.contact_id.setTextFormat(Qt.TextFormat.PlainText)
        self.contact_id.setWordWrap(True)

        result_layout.addWidget(self.display_name)
        result_layout.addWidget(self.contact_id)

        layout.addWidget(result)

        self.feedback = QLabel("")
        self.feedback.setObjectName("errorText")
        self.feedback.setTextFormat(Qt.TextFormat.PlainText)
        self.feedback.setWordWrap(True)

        layout.addWidget(self.feedback)

        self.add_button = QPushButton("Send Friend Request")
        self.add_button.setObjectName("primaryButton")
        self.add_button.setEnabled(False)
        self.add_button.clicked.connect(self._submit_request)

        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.clicked.connect(self.reject)

        buttons = QHBoxLayout()
        buttons.addWidget(self.add_button, 1)
        buttons.addWidget(self.cancel_button)

        layout.addLayout(buttons)

    def _selection_changed(self) -> None:
        """Clear the selected contact when the search text changes."""
        self._receiver_id = ""
        self.display_name.setText("No contact selected")
        self.contact_id.clear()
        self.feedback.clear()
        self.add_button.setEnabled(False)

    def _submit_search(self) -> None:
        """Validate the username and request a user search."""
        if self._busy:
            return

        username = self.username.text().strip()

        self._selection_changed()

        if not re.fullmatch(r"[a-zA-Z0-9_]{3,32}", username):
            self.feedback.setText("Enter a valid Port2K ID.")
            return

        self.feedback.setText("Searching...")
        self.set_busy(True)
        self.search_requested.emit(username)

    def _submit_request(self) -> None:
        """Request a friendship with the selected contact."""
        if self._busy or not self._receiver_id:
            return

        self.feedback.setText("Sending friend request...")
        self.set_busy(True)
        self.add_requested.emit(self._receiver_id)

    def set_busy(self, busy: bool) -> None:
        """Enable or disable controls during a network operation.

        Args:
            busy: Whether a contact operation is in progress.
        """
        self._busy = busy

        self.username.setEnabled(not busy)
        self.search_button.setEnabled(not busy)
        self.cancel_button.setEnabled(not busy)
        self.add_button.setEnabled(
            not busy and bool(self._receiver_id)
        )

    def show_result(self, user: dict[str, str]) -> None:
        """Display a discovered user and their friendship status.

        Args:
            user: Public contact profile returned by the server.
        """
        self.display_name.setText(user["display_name"])
        self.contact_id.setText(f"Port2K ID: {user['username']}")

        relationship = user["relationship"]
        self._receiver_id = ""

        messages = {
            "none": "User found.",
            "pending": "A friend request is already pending.",
            "accepted": "This user is already your friend.",
            "declined": "A previous friend request was declined.",
        }

        if relationship == "none":
            self._receiver_id = user["user_id"]

        self.feedback.setText(messages[relationship])
        self.set_busy(False)

    def show_request_sent(self) -> None:
        """Confirm that a friendship request was sent successfully."""
        self._receiver_id = ""
        self.feedback.setText("Friend request sent successfully!")
        self.set_busy(False)

    def show_error(self, message: str) -> None:
        """Display an error returned by the contact operation.

        Args:
            message: Error message to display.
        """
        self._receiver_id = ""
        self.feedback.setText(message)
        self.set_busy(False)

    def reset(self) -> None:
        """Restore the initial contact discovery state."""
        self.set_busy(False)
        self.username.clear()
        self._selection_changed()
        self.username.setFocus()

    def reject(self) -> None:
        """Prevent closing the dialog during a network operation."""
        if not self._busy:
            super().reject()
