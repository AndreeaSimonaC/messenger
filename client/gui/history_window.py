"""Provide a graphical viewer for persistent message history."""

from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QComboBox,
    QLabel,
    QMainWindow,
    QVBoxLayout,
    QWidget,
)

from client.gui.emoticon_widgets import EmoticonTranscript
from client.history import HistoryStore


class HistoryWindow(QMainWindow):
    """Display locally stored conversations for one account."""

    def __init__(
        self,
        history: HistoryStore,
        profile: dict[str, str],
        parent: QWidget | None = None,
    ) -> None:
        """Initialize the message history viewer.

        Args:
            history: Authenticated account's local history store.
            profile: Authenticated user's public profile.
            parent: Optional parent window.
        """
        super().__init__(parent, Qt.WindowType.Window)

        self._history = history
        self._profile = profile.copy()
        self._contacts: dict[str, dict[str, str]] = {}

        self.setWindowTitle("Port2K - Message History")
        self.resize(520, 460)
        self.setMinimumSize(380, 300)

        self._build_ui()

    def _build_ui(self) -> None:
        """Create the contact selector and history display."""
        central = QWidget()
        layout = QVBoxLayout(central)

        layout.addWidget(QLabel("Conversation with:"))

        self.contact_selector = QComboBox()
        self.contact_selector.currentIndexChanged.connect(
            self._display_messages,
        )

        layout.addWidget(self.contact_selector)

        self.transcript = EmoticonTranscript()

        layout.addWidget(self.transcript, 1)

        self.setCentralWidget(central)
        self.statusBar().showMessage("Local message history")

    def refresh(
        self,
        contacts: dict[str, dict[str, str]] | None = None,
        contact_id: str = "",
    ) -> None:
        """Refresh available contacts and their conversation history.

        Args:
            contacts: Updated public contact profiles, if provided.
            contact_id: Contact to select when opening the viewer.
        """
        if contacts is not None:
            self._contacts = contacts.copy()

        selected = contact_id or self.contact_selector.currentData()

        identifiers = (
            set(self._history.contact_ids()) | set(self._contacts)
        )

        self.contact_selector.blockSignals(True)
        self.contact_selector.clear()

        for identifier in sorted(identifiers):
            contact = self._contacts.get(identifier, {})
            name = contact.get("display_name", identifier)
            username = contact.get("username", "")

            if username and username != name:
                name = f"{name} ({username})"

            self.contact_selector.addItem(name, identifier)

        index = self.contact_selector.findData(selected)

        if index >= 0:
            self.contact_selector.setCurrentIndex(index)

        self.contact_selector.blockSignals(False)
        self._display_messages()

    def _display_messages(self) -> None:
        """Display stored messages for the selected contact."""
        self.transcript.clear()

        contact_id = self.contact_selector.currentData()

        if not isinstance(contact_id, str):
            self.transcript.setPlainText(
                "No conversations available.",
            )
            return

        messages = self._history.load_conversation(contact_id)

        contact = self._contacts.get(contact_id, {})
        contact_name = contact.get("display_name", contact_id)

        if not messages:
            self.transcript.setPlainText("No saved messages.")

        cursor = self.transcript.textCursor()

        for message in messages:
            timestamp = datetime.fromisoformat(
                message["timestamp"],
            ).astimezone().strftime("%d.%m.%Y %H:%M:%S")

            name = (
                self._profile["display_name"]
                if message["sender_id"] == self._history.user_id
                else contact_name
            )

            cursor.insertText(f"[{timestamp}] {name}\n")

            self.transcript.insert_emoticons(
                cursor,
                message["content"] + "\n\n",
            )

        self.transcript.moveCursor(
            QTextCursor.MoveOperation.Start,
        )

        self.statusBar().showMessage(
            f"{len(messages)} stored messages",
        )
