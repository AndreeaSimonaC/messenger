"""Provide classic and tabbed Port2K conversation interfaces."""

from datetime import datetime

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import (
    QColor,
    QKeyEvent,
    QTextCharFormat,
    QTextCursor,
)
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPlainTextEdit,
    QPushButton,
    QStatusBar,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from client.gui.emoticon_widgets import (
    EmoticonPicker,
    EmoticonTranscript,
)
from client.gui.profile_dialog import avatar_pixmap
from shared.message_validation import validate_content


class MessageEditor(QPlainTextEdit):
    """Provide keyboard shortcuts for composing messages."""

    submitted = Signal()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        """Submit with Enter or insert a newline with Shift+Enter.

        Args:
            event: Keyboard event received by the editor.
        """
        if (
            event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
            and event.modifiers() == Qt.KeyboardModifier.NoModifier
        ):
            self.submitted.emit()
            event.accept()
            return

        super().keyPressEvent(event)


class ConversationWidget(QWidget):
    """Display messages and profile information for one contact."""

    send_requested = Signal(str, str)
    send_image_requested = Signal(str, str)
    history_requested = Signal(str)
    title_changed = Signal(str)

    def __init__(
        self,
        own_profile: dict[str, str],
        contact: dict[str, str],
        parent: QWidget | None = None,
    ) -> None:
        """Initialize a reusable conversation widget.

        Args:
            own_profile: Authenticated user's public profile.
            contact: Recipient's public profile.
            parent: Optional parent widget.
        """
        super().__init__(parent)

        self._own_profile = own_profile.copy()
        self._contact = contact.copy()
        self.recipient_id = contact["user_id"]
        self._message_ids: set[str] = set()
        self._busy = False
        self._attachment_buttons: list[QPushButton] = []

        self._build_ui()
        self.update_contact(contact)

    def _build_ui(self) -> None:
        """Create conversation controls and their layout."""
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.setSpacing(4)

        toolbar = self._create_toolbar(
            ("Webcam", "Voice", "Games", "Photos"),
        )

        history_button = QPushButton("History")
        history_button.clicked.connect(self._request_history)

        toolbar.insertWidget(toolbar.count() - 1, history_button)
        layout.addLayout(toolbar)

        self.presence = QLabel()
        self.presence.setObjectName("conversationPresence")
        self.presence.setTextFormat(Qt.TextFormat.PlainText)
        layout.addWidget(self.presence)

        body = QHBoxLayout()
        conversation = QVBoxLayout()

        old_messages = QPushButton("View old messages")
        old_messages.setObjectName("linkButton")
        old_messages.clicked.connect(self._request_history)

        conversation.addWidget(
            old_messages, 0, Qt.AlignmentFlag.AlignLeft,
        )

        self.transcript = EmoticonTranscript()
        conversation.addWidget(self.transcript, 1)

        conversation.addLayout(self._create_toolbar(
            ("Emojis", "Font", "BUZZ", "Attach"),
        ))

        composer = QHBoxLayout()

        self.editor = MessageEditor()
        self.editor.setPlaceholderText("Type a message...")
        self.editor.setFixedHeight(65)
        self.editor.submitted.connect(self._submit)

        self.send_button = QPushButton("Send")
        self.send_button.setObjectName("primaryButton")
        self.send_button.setFixedSize(72, 32)
        self.send_button.clicked.connect(self._submit)

        composer.addWidget(self.editor, 1)
        composer.addWidget(
            self.send_button, 0, Qt.AlignmentFlag.AlignBottom,
        )

        conversation.addLayout(composer)
        body.addLayout(conversation, 1)
        body.addWidget(self._create_profile_sidebar())

        layout.addLayout(body, 1)

        self._status = QStatusBar(self)
        self._status.setSizeGripEnabled(False)
        layout.addWidget(self._status)

        self._status.showMessage("Connected to Port2K")

    def _create_toolbar(
        self, names: tuple[str, ...],
    ) -> QHBoxLayout:
        """Create controls reserved for future messenger features.

        Args:
            names: Labels for the toolbar buttons.

        Returns:
            Toolbar layout.
        """
        toolbar = QHBoxLayout()
        toolbar.setSpacing(4)

        for name in names:
            button = QPushButton(name)

            if name == "Emojis":
                button.clicked.connect(self._show_emoticons)
                button.setToolTip("Choose an emoticon.")

            elif name in ("Photos", "Attach"):
                button.clicked.connect(self._select_image)
                button.setToolTip("Send a PNG or JPEG image.")
                self._attachment_buttons.append(button)

            else:
                button.setEnabled(False)
                button.setToolTip("Available in a future phase.")

            toolbar.addWidget(button)

        toolbar.addStretch()
        return toolbar

    def _show_emoticons(self) -> None:
        """Open the emoticon picker for the current conversation."""
        if self._busy:
            return

        picker = EmoticonPicker(
            self.transcript.emoticons,
            self,
        )

        picker.selected.connect(self.editor.insertPlainText)
        picker.exec()
        picker.deleteLater()

        self.editor.setFocus()

    def _create_profile_sidebar(self) -> QFrame:
        """Create the profile area for both participants.

        Returns:
            Sidebar containing participant avatars and names.
        """
        sidebar = QFrame()
        sidebar.setObjectName("conversationSidebar")
        sidebar.setFixedWidth(96)

        sidebar.setStyleSheet("""
            QFrame#conversationSidebar {
                background-color: #e5e9d8;
                border: 1px solid #a6b0a1;
            }
        """)

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(7, 8, 7, 8)

        self.contact_avatar = QLabel()
        self.contact_avatar.setAlignment(
            Qt.AlignmentFlag.AlignCenter,
        )

        self.contact_name = QLabel()
        self.contact_name.setTextFormat(Qt.TextFormat.PlainText)
        self.contact_name.setAlignment(
            Qt.AlignmentFlag.AlignCenter,
        )
        self.contact_name.setWordWrap(True)

        self.contact_status = QLabel()
        self.contact_status.setTextFormat(Qt.TextFormat.PlainText)
        self.contact_status.setWordWrap(True)

        self.status_message = QLabel()
        self.status_message.setTextFormat(Qt.TextFormat.PlainText)
        self.status_message.setWordWrap(True)

        layout.addWidget(self.contact_avatar)
        layout.addWidget(self.contact_name)
        layout.addWidget(self.contact_status)
        layout.addWidget(self.status_message)
        layout.addStretch()

        self.own_avatar = QLabel()
        self.own_avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.own_name = QLabel()
        self.own_name.setTextFormat(Qt.TextFormat.PlainText)
        self.own_name.setWordWrap(True)
        self.own_name.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addWidget(self.own_avatar)
        layout.addWidget(self.own_name)

        self.update_own_profile(self._own_profile)

        return sidebar

    def update_contact(self, contact: dict[str, str]) -> None:
        """Update the recipient's profile information.

        Args:
            contact: Updated recipient profile.
        """
        if contact["user_id"] != self.recipient_id:
            return

        self._contact = contact.copy()

        name = contact["display_name"]
        status = contact.get("status", "Offline")

        self.setWindowTitle(name)
        self.title_changed.emit(name)

        self.presence.setText(f"\u25cf {name}  |  {status}")
        self.contact_name.setText(name)
        self.contact_status.setText(status)
        self.status_message.setText(
            contact.get("status_message", ""),
        )

        self.contact_avatar.setPixmap(
            avatar_pixmap(contact.get("avatar", ""), 72),
        )

    def update_own_profile(self, profile: dict[str, str]) -> None:
        """Update the authenticated user's displayed profile.

        Args:
            profile: Current authenticated user profile.
        """
        self._own_profile = profile.copy()
        self.own_name.setText(profile["display_name"])

        self.own_avatar.setPixmap(
            avatar_pixmap(profile.get("avatar", ""), 72),
        )

    def _request_history(self) -> None:
        """Request the complete history for this contact."""
        self.history_requested.emit(self.recipient_id)

    def _select_image(self) -> None:
        """Select an image and submit it for transmission."""
        if self._busy:
            return

        path, _ = QFileDialog.getOpenFileName(
            self,
            "Send an image",
            "",
            "Images (*.png *.jpg *.jpeg)",
        )

        if not path:
            return

        self.set_busy(True)
        self._status.showMessage("Sending image...")

        self.send_image_requested.emit(
            self.recipient_id, path,
        )


    def _submit(self) -> None:
        """Validate and submit the current message draft."""
        if self._busy:
            return

        try:
            content = validate_content(self.editor.toPlainText())
        except ValueError as error:
            self._status.showMessage(str(error), 5000)
            return

        self.set_busy(True)
        self.send_requested.emit(self.recipient_id, content)

    def set_busy(self, busy: bool) -> None:
        """Update message submission controls.

        Args:
            busy: Whether a message request is in progress.
        """
        self._busy = busy
        self.editor.setReadOnly(busy)
        self.send_button.setEnabled(not busy)
        for button in self._attachment_buttons:
            button.setEnabled(not busy)
        if busy:
            self._status.showMessage("Sending message...")

    def append_message(self, message: dict[str, object]) -> None:
        """Display a message belonging to this conversation.

        Args:
            message: Validated message and its metadata.
        """
        participants = {
            message["sender_id"],
            message["recipient_id"],
        }

        if participants != {
            self._own_profile["user_id"],
            self.recipient_id,
        }:
            return

        message_id = message["message_id"]

        if message_id in self._message_ids:
            return

        self._message_ids.add(message_id)

        outgoing = (
            message["sender_id"] == self._own_profile["user_id"]
        )

        name = (
            self._own_profile["display_name"]
            if outgoing
            else self._contact["display_name"]
        )

        timestamp = datetime.fromisoformat(
            message["timestamp"],
        ).astimezone().strftime("%d.%m.%Y %H:%M")

        header = QTextCharFormat()
        header.setForeground(
            QColor("#315e9d" if outgoing else "#48794c"),
        )
        header.setFontWeight(700)

        content = QTextCharFormat()
        content.setForeground(QColor("#263b2b"))

        cursor = self.transcript.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)

        cursor.insertText(f"[{timestamp}] {name}: ", header)

        self.transcript.insert_message_content(
            cursor,
            message["content"],
            content,
        )

        self.transcript.setTextCursor(cursor)
        self.transcript.ensureCursorVisible()

    def show_sent_message(self, message: dict[str, object]) -> None:
        """Display an accepted message and restore its controls."""
        self.append_message(message)

        if isinstance(message["content"], str):
            self.editor.clear()

        self.set_busy(False)
        self.editor.setFocus()
        self._status.showMessage("Message sent.", 3000)

    def show_send_error(self, message: str) -> None:
        """Restore message controls after a rejected request.

        Args:
            message: Error returned by the messaging service.
        """
        self.set_busy(False)
        self.editor.setFocus()
        self._status.showMessage(message, 5000)


class ConversationWindow(QMainWindow):
    """Host a single conversation in an independent window."""

    def __init__(
        self,
        conversation: ConversationWidget,
        parent: QWidget | None = None,
    ) -> None:
        """Initialize a classic conversation window.

        Args:
            conversation: Conversation widget to display.
            parent: Optional parent widget.
        """
        super().__init__(parent, Qt.WindowType.Window)

        self.conversation = conversation
        self.setCentralWidget(conversation)

        self.resize(540, 520)
        self.setMinimumSize(420, 400)

        self._update_title(conversation.windowTitle())
        conversation.title_changed.connect(self._update_title)

        menu = self.menuBar().addMenu("Conversation")
        menu.addAction("Close", self.close)

        edit = self.menuBar().addMenu("Edit")
        edit.addAction("Copy message", conversation.transcript.copy)
        edit.addAction("Copy text", conversation.editor.copy)
        edit.addAction("Paste", conversation.editor.paste)

    def _update_title(self, name: str) -> None:
        """Refresh the window title after a contact name change.

        Args:
            name: Recipient's current display name.
        """
        self.setWindowTitle(f"Port2K - {name}")


class TabbedConversationWindow(QMainWindow):
    """Host multiple independent conversations in tabs."""

    def __init__(self, parent: QWidget | None = None) -> None:
        """Initialize the tabbed conversation container.

        Args:
            parent: Optional parent widget.
        """
        super().__init__(parent, Qt.WindowType.Window)

        self.setWindowTitle("Port2K - Conversations")
        self.resize(600, 560)
        self.setMinimumSize(450, 420)

        self.tabs = QTabWidget()
        self.tabs.setTabPosition(QTabWidget.TabPosition.South)
        self.tabs.setTabsClosable(True)
        self.tabs.setMovable(True)
        self.tabs.tabBar().setExpanding(False)

        self.tabs.tabCloseRequested.connect(self._close_tab)

        self.setCentralWidget(self.tabs)

        menu = self.menuBar().addMenu("Conversation")
        menu.addAction("Close conversation", self._close_current)
        menu.addAction("Close window", self.close)

    def show_conversation(
        self, conversation: ConversationWidget,
    ) -> None:
        """Open or select an existing conversation tab.

        Args:
            conversation: Conversation widget to display.
        """
        index = self.tabs.indexOf(conversation)

        if index < 0:
            index = self.tabs.addTab(
                conversation, conversation.windowTitle(),
            )

            conversation.title_changed.connect(
                self._update_tab_title,
            )

        self.tabs.setCurrentIndex(index)

        if self.isMinimized():
            self.showNormal()
        else:
            self.show()

        self.raise_()
        self.activateWindow()

    def _update_tab_title(self, name: str) -> None:
        """Update the title of the conversation emitting the signal.

        Args:
            name: Updated recipient display name.
        """
        conversation = self.sender()

        if isinstance(conversation, ConversationWidget):
            index = self.tabs.indexOf(conversation)

            if index >= 0:
                self.tabs.setTabText(index, name)

    def _close_current(self) -> None:
        """Close the currently selected conversation tab."""
        self._close_tab(self.tabs.currentIndex())

    def _close_tab(self, index: int) -> None:
        """Detach a conversation without deleting its messages.

        Args:
            index: Index of the selected conversation tab.
        """
        conversation = self.tabs.widget(index)

        if not isinstance(conversation, ConversationWidget):
            return

        conversation.title_changed.disconnect(
            self._update_tab_title,
        )

        self.tabs.removeTab(index)
        conversation.hide()
        conversation.setParent(None)

        if self.tabs.count() == 0:
            self.hide()
