"""Provide the blocked contacts management dialog."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class BlockedContactsDialog(QDialog):
    """Display and manage the current account's blocked contacts.

    Signals:
        refresh_requested: Request the current blocked contact list.
        unblock_requested: Request removal of a selected block.
    """

    refresh_requested = Signal()
    unblock_requested = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        """Initialize the blocked contacts dialog.

        Args:
            parent: Optional parent window.
        """
        super().__init__(parent)

        self._busy = False

        self.setWindowTitle("Port2K - Blocked Contacts")
        self.setMinimumSize(350, 380)
        self.resize(350, 400)

        self._build_ui()

    def _build_ui(self) -> None:
        """Create and arrange blocked contact controls."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        heading = QLabel("Blocked Contacts")
        heading.setObjectName("heading")
        layout.addWidget(heading)

        description = QLabel(
            "Manage the accounts you have blocked."
        )
        description.setWordWrap(True)
        layout.addWidget(description)

        self.contacts = QListWidget()
        self.contacts.itemSelectionChanged.connect(
            self._update_selection,
        )

        layout.addWidget(self.contacts, 1)

        self.feedback = QLabel()
        self.feedback.setWordWrap(True)
        self.feedback.setTextFormat(Qt.TextFormat.PlainText)

        layout.addWidget(self.feedback)

        controls = QHBoxLayout()

        self.refresh_button = QPushButton("Refresh")
        self.refresh_button.clicked.connect(self._refresh)

        self.unblock_button = QPushButton("Unblock")
        self.unblock_button.setObjectName("primaryButton")
        self.unblock_button.setEnabled(False)
        self.unblock_button.clicked.connect(self._unblock)

        close_button = QPushButton("Close")
        close_button.clicked.connect(self.reject)

        controls.addWidget(self.refresh_button)
        controls.addWidget(self.unblock_button)
        controls.addWidget(close_button)

        layout.addLayout(controls)

    def set_contacts(self, contacts: list[dict[str, str]]) -> None:
        """Display the blocked accounts returned by the server.

        Args:
            contacts: Current list of blocked account profiles.
        """
        self.contacts.clear()

        for contact in contacts:
            name = contact["display_name"]
            username = contact["username"]

            item = QListWidgetItem(f"{name}\n{username}")
            item.setData(
                Qt.ItemDataRole.UserRole, contact["user_id"],
            )

            self.contacts.addItem(item)

        self.set_busy(False)

        self.feedback.setText(
            f"{len(contacts)} blocked contact(s)."
            if contacts else "No blocked contacts."
        )

    def _update_selection(self) -> None:
        """Update the availability of the unblock action."""
        self.unblock_button.setEnabled(
            not self._busy
            and self.contacts.currentItem() is not None,
        )

    def set_busy(self, busy: bool) -> None:
        """Enable or disable controls during a request.

        Args:
            busy: Whether a contact request is pending.
        """
        self._busy = busy

        self.contacts.setEnabled(not busy)
        self.refresh_button.setEnabled(not busy)
        self._update_selection()

        if busy:
            self.feedback.setText("Please wait...")

    def _refresh(self) -> None:
        """Request the current blocked contact list."""
        self.set_busy(True)
        self.refresh_requested.emit()

    def _unblock(self) -> None:
        """Confirm and request removal of a selected block."""
        item = self.contacts.currentItem()

        if item is None or self._busy:
            return

        contact_id = item.data(Qt.ItemDataRole.UserRole)

        answer = QMessageBox.question(
            self,
            "Unblock Contact",
            "Unblock this contact?\n\n"
            "You can send friend requests to each other again "
            "unless another block remains active.",
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )

        if answer != QMessageBox.StandardButton.Yes:
            return

        self.set_busy(True)
        self.unblock_requested.emit(contact_id)

    def show_error(self, message: str) -> None:
        """Display an unsuccessful contact operation.

        Args:
            message: Error returned by the server.
        """
        self.set_busy(False)
        self.feedback.setText(message)

    def reset(self) -> None:
        """Clear the dialog when the account session ends."""
        self.contacts.clear()
        self.set_busy(False)
        self.feedback.clear()
