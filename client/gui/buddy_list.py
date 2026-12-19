"""Provide the Port2K buddy list and presence controls."""

from html import escape

from PySide6.QtCore import QPoint, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QStyle,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from client.gui.profile_dialog import avatar_pixmap
from client.gui.theme import create_logo

STATUS_COLORS = {
    "Available": "#79BD26",
    "Busy": "#D95145",
    "Away": "#E8AE35",
    "Invisible": "#8294AB",
    "Offline": "#AAAAAA",
}

NAME_ROLE = Qt.ItemDataRole.UserRole.value
USERNAME_ROLE = NAME_ROLE + 1
USER_ID_ROLE = NAME_ROLE + 2
FRIENDSHIP_ID_ROLE = NAME_ROLE + 3
STATUS_ROLE = NAME_ROLE + 4


def create_status_icon(status: str, size: int = 18) -> QIcon:
    """Create a colored icon representing a presence status.

    Args:
        status: Presence status to represent.
        size: Icon dimensions in pixels.

    Returns:
        Generated presence icon.
    """
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)

    color = QColor(STATUS_COLORS.get(status, "#AAAAAA"))

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    painter.setBrush(color)
    painter.setPen(color.darker(140))
    painter.drawEllipse(1, 1, size - 3, size - 3)

    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(255, 255, 255, 130))
    painter.drawEllipse(4, 3, size // 3, size // 4)
    painter.end()

    icon = QIcon(pixmap)
    icon.addPixmap(pixmap, QIcon.Mode.Disabled)

    return icon


def create_friend_icon(avatar: str, status: str) -> QIcon:
    """Combine a contact avatar with its presence indicator.

    Args:
        avatar: Base64 contact avatar.
        status: Public contact presence status.

    Returns:
        Contact icon containing the avatar and presence indicator.
    """
    pixmap = QPixmap(36, 36)
    pixmap.fill(Qt.GlobalColor.transparent)

    image = avatar_pixmap(avatar, 32)
    indicator = create_status_icon(status, 12).pixmap(12, 12)

    painter = QPainter(pixmap)

    painter.drawPixmap(
        (36 - image.width()) // 2,
        (36 - image.height()) // 2,
        image,
    )

    painter.drawPixmap(24, 24, indicator)
    painter.end()

    return QIcon(pixmap)


class BuddyListWindow(QMainWindow):
    """Display the user profile, presence and contact list.

    Signals:
        logout_requested: Request the end of the current session.
        add_contact_requested: Request the contact search dialog.
        friend_requests_requested: Request incoming friend requests.
        status_change_requested: Request a presence status update.
        status_message_requested: Request a personal message update.
        profile_requested: Request the public profile editor.
        contact_operation_requested: Request a contact operation.
        blocked_contacts_requested: Request the blocked contact dialog.
    """

    logout_requested = Signal()
    add_contact_requested = Signal()
    friend_requests_requested = Signal()
    status_change_requested = Signal(str)
    status_message_requested = Signal(str)
    profile_requested = Signal()
    contact_operation_requested = Signal(str, str)
    blocked_contacts_requested = Signal()
    conversation_requested = Signal(str)
    history_requested = Signal()

    def __init__(self) -> None:
        """Initialize the buddy list window."""
        super().__init__()

        self._friends: list[dict[str, str]] | None = None
        self._unread_counts: dict[str, int] = {}
        self._authenticated = False
        self._confirmed_status = "Offline"
        self._status_pending = False
        self._confirmed_message = ""
        self._message_pending = False

        self.setObjectName("buddyWindow")
        self.setWindowTitle("Port2K Messenger - Preview")
        self.setMinimumSize(320, 600)
        self.resize(350, 720)

        self._build_ui()

    def _build_ui(self) -> None:
        """Create and arrange the main buddy list sections."""
        central = QWidget()
        central.setObjectName("buddyCentral")

        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        header = QFrame()
        header.setObjectName("buddyHeader")

        header_layout = QVBoxLayout(header)
        header_layout.setContentsMargins(10, 10, 10, 8)
        header_layout.setSpacing(8)
        header_layout.addWidget(self._create_profile())
        header_layout.addWidget(self._create_toolbar())

        layout.addWidget(header)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(8, 8, 8, 8)
        content_layout.setSpacing(7)

        self.search = QLineEdit()
        self.search.setObjectName("contactSearch")
        self.search.setPlaceholderText("Find a contact...")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._filter_contacts)

        content_layout.addWidget(self.search)

        self.requests_button = QPushButton("Friend Requests")
        self.requests_button.setObjectName("primaryButton")
        self.requests_button.clicked.connect(
            self.friend_requests_requested.emit,
        )
        self.requests_button.hide()

        content_layout.addWidget(self.requests_button)
        content_layout.addWidget(self._create_contacts(), 1)
        content_layout.addWidget(self._create_banner())

        layout.addWidget(content, 1)

        self.setCentralWidget(central)
        self._create_menu()
        self.statusBar().showMessage("Preview mode | Demo contacts")

    def _create_profile(self) -> QWidget:
        """Create the profile and presence controls.

        Returns:
            Widget containing the current user profile.
        """
        panel = QWidget()

        layout = QHBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        self.avatar_button = QPushButton()
        self.avatar_button.setObjectName("profileAvatar")
        self.avatar_button.setFixedSize(72, 72)
        self.avatar_button.setIconSize(QSize(64, 64))
        self.avatar_button.setIcon(QIcon(avatar_pixmap("", 64)))
        self.avatar_button.setToolTip("Edit My Profile")
        self.avatar_button.setEnabled(False)
        self.avatar_button.clicked.connect(self.profile_requested.emit)

        layout.addWidget(self.avatar_button)

        profile = QVBoxLayout()
        profile.setSpacing(4)

        self.display_name = QLabel("Guest")
        self.display_name.setObjectName("profileName")
        self.display_name.setTextFormat(Qt.TextFormat.PlainText)

        self.status = QComboBox()
        self.status.setObjectName("presenceCombo")

        self._configure_status("Offline")

        self.status.currentTextChanged.connect(self._change_status)

        self.status_message = QLineEdit()
        self.status_message.setObjectName("personalMessage")
        self.status_message.setPlaceholderText(
            "Share a status message..."
        )
        self.status_message.setMaxLength(100)
        self.status_message.setToolTip("Press Enter to save your message.")
        self.status_message.returnPressed.connect(
            self._submit_status_message,
        )

        profile.addWidget(self.display_name)
        profile.addWidget(self.status)
        profile.addWidget(self.status_message)

        layout.addLayout(profile, 1)

        return panel

    def _create_toolbar(self) -> QWidget:
        """Create shortcuts for messenger activities.

        Returns:
            Widget containing the activity buttons.
        """
        toolbar = QWidget()
        layout = QHBoxLayout(toolbar)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(3)

        standard = QStyle.StandardPixmap

        activities = [
            ("Add", standard.SP_FileDialogNewFolder),
            ("IM", standard.SP_MessageBoxInformation),
            ("Mail", standard.SP_FileIcon),
            ("Games", standard.SP_ComputerIcon),
            ("Skins", standard.SP_DesktopIcon),
        ]

        for name, icon in activities:
            button = QToolButton()
            button.setObjectName("activityButton")
            button.setText(name)
            button.setIcon(self.style().standardIcon(icon))
            button.setIconSize(QSize(26, 26))
            button.setToolButtonStyle(
                Qt.ToolButtonStyle.ToolButtonTextUnderIcon,
            )

            if name == "Add":
                button.setToolTip("Add a Contact")
                button.clicked.connect(
                    self.add_contact_requested.emit,
                )
            elif name == "IM":
                button.setToolTip("Send a message")
                button.clicked.connect(self._open_selected_contact)

            else:
                button.setToolTip(f"{name} - coming soon")
                button.clicked.connect(self._show_feature_notice)

            layout.addWidget(button, 1)

        return toolbar

    def _create_contacts(self) -> QTreeWidget:
        """Create the contact tree.

        Returns:
            Tree widget containing contact groups.
        """
        self.contacts = QTreeWidget()
        self.contacts.setObjectName("contactTree")
        self.contacts.setHeaderHidden(True)
        self.contacts.setIndentation(15)
        self.contacts.setIconSize(QSize(36, 36))
        self.contacts.setAnimated(True)

        self._populate_preview_contacts()

        self.contacts.itemDoubleClicked.connect(self._open_contact)

        self.contacts.setContextMenuPolicy(
            Qt.ContextMenuPolicy.CustomContextMenu,
        )
        self.contacts.customContextMenuRequested.connect(
            self._show_contact_menu,
        )

        return self.contacts

    def _populate_preview_contacts(self) -> None:
        """Populate the contact tree with demonstration contacts."""
        friends = self._add_group("Friends (3/5)")
        family = self._add_group("Family (1/2)")
        others = self._add_group("Other Contacts (0/1)")

        self._add_contact(friends, "Alpha", "Available", "Hey there!")
        self._add_contact(
            friends, "Bravo", "Available", "Listening to music",
        )
        self._add_contact(friends, "Charlie", "Busy", "Studying...")
        self._add_contact(friends, "Delta", "Offline")
        self._add_contact(friends, "Echo", "Offline")

        self._add_contact(family, "Foxtrot", "Away", "Be right back")
        self._add_contact(family, "Golf", "Offline")
        self._add_contact(others, "Hotel", "Offline")

        friends.setExpanded(True)
        family.setExpanded(False)
        others.setExpanded(False)

    def _add_group(self, name: str) -> QTreeWidgetItem:
        """Create a contact group.

        Args:
            name: Name displayed for the group.

        Returns:
            Created contact group item.
        """
        group = QTreeWidgetItem(self.contacts, [name])

        font = QFont("Tahoma")
        font.setBold(True)

        group.setFont(0, font)
        group.setBackground(0, QColor("#E1EBD5"))
        group.setForeground(0, QColor("#205C42"))

        return group

    def _add_contact(self, group: QTreeWidgetItem, name: str,
                     status: str, message: str = "") -> None:
        """Add a demonstration contact to a group.

        Args:
            group: Parent contact group.
            name: Contact display name.
            status: Contact presence status.
            message: Optional personal status message.
        """
        text = f"{name}\n{message}" if message else name

        item = QTreeWidgetItem(group, [text])
        item.setIcon(0, create_status_icon(status))
        item.setSizeHint(0, QSize(0, 42 if message else 29))
        item.setData(0, NAME_ROLE, name)
        item.setToolTip(0, f"{name} - {status}")

        if status == "Offline":
            item.setForeground(0, QColor("#999999"))

    def _add_friend(self, group: QTreeWidgetItem,
                    friend: dict[str, str]) -> QTreeWidgetItem:
        """Add an authenticated user's friend to the contact tree.

        Args:
            group: Parent contact group.
            friend: Public friend profile and presence information.

        Returns:
            Created friend item.
        """
        name = friend["display_name"]
        username = friend["username"]
        status = friend["status"]

        details = status

        if name.casefold() != username.casefold():
            details = f"{username} - {status}"

        message = friend.get("status_message", "")

        unread = self._unread_counts.get(friend["user_id"], 0)
        title = f"{name} ({unread} new)" if unread else name
        text = f"{title}\n{details}"

        if message:
            text += f"\n{message}"

        item = QTreeWidgetItem(group, [text])

        item.setIcon(
            0, create_friend_icon(friend.get("avatar", ""), status),
        )
        item.setSizeHint(0, QSize(0, 60 if message else 42))

        item.setData(0, NAME_ROLE, name)
        item.setData(0, USERNAME_ROLE, username)
        item.setData(0, USER_ID_ROLE, friend["user_id"])
        item.setData(0, FRIENDSHIP_ID_ROLE, friend["friendship_id"])
        item.setData(0, STATUS_ROLE, status)

        tooltip = (
            f"Port2K ID: {escape(username)}<br>"
            f"Status: {escape(status)}"
        )

        if message:
            tooltip += f"<br>{escape(message)}"

        item.setToolTip(0, tooltip)

        if status == "Offline":
            item.setForeground(0, QColor("#999999"))

        return item

    def _create_banner(self) -> QFrame:
        """Create the Port2K branding banner.

        Returns:
            Frame containing the logo and slogan.
        """
        banner = QFrame()
        banner.setObjectName("buddyBanner")

        layout = QVBoxLayout(banner)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(3)

        layout.addWidget(create_logo(170, 45))

        slogan = QLabel("Good times never go offline.")
        slogan.setObjectName("bannerSlogan")
        slogan.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addWidget(slogan)

        return banner

    def _create_menu(self) -> None:
        """Create the messenger menu bar."""
        messenger = self.menuBar().addMenu("Messenger")
        messenger.addAction(
            "Edit My Profile", self.profile_requested.emit,
        )
        messenger.addSeparator()
        messenger.addAction("Sign Out", self.logout_requested.emit)
        messenger.addSeparator()
        messenger.addAction("Exit", self.close)

        contacts = self.menuBar().addMenu("Contacts")
        contacts.addAction(
            "Add a Contact", self.add_contact_requested.emit,
        )

        contacts.addAction(
            "Blocked Contacts", self.blocked_contacts_requested.emit,
        )

        self.requests_action = contacts.addAction(
            "Friend Requests", self.friend_requests_requested.emit,
        )

        contacts.addSeparator()
        contacts.addAction("Expand All", self.contacts.expandAll)
        contacts.addAction("Collapse All", self.contacts.collapseAll)

        actions = self.menuBar().addMenu("Actions")
        actions.addAction("Send Message", self._open_selected_contact)
        actions.addAction("Message History", self.history_requested.emit)
        actions.addAction("Games", self._show_feature_notice)
        actions.addAction("Change Skin", self._show_feature_notice)

        help_menu = self.menuBar().addMenu("Help")
        help_menu.addAction("About Port2K", self._show_about)

    def _filter_contacts(self, query: str) -> None:
        """Filter contacts by display name or username.

        Args:
            query: Search text entered by the user.
        """
        query = query.strip().casefold()

        for index in range(self.contacts.topLevelItemCount()):
            group = self.contacts.topLevelItem(index)
            visible = False

            for child_index in range(group.childCount()):
                item = group.child(child_index)

                name = str(item.data(0, NAME_ROLE) or "").casefold()
                username = str(
                    item.data(0, USERNAME_ROLE) or ""
                ).casefold()

                matches = query in name or query in username
                item.setHidden(not matches)

                if matches:
                    visible = True

            group.setHidden(bool(query) and not visible)

            if query and visible:
                group.setExpanded(True)

    def _configure_status(self, status: str) -> None:
        """Presence options without emitting signals.

        Args:
            status: Presence status to select.
        """
        previous = self.status.blockSignals(True)

        try:
            self.status.clear()

            for option in STATUS_COLORS:
                if self._authenticated and option == "Offline":
                    continue

                self.status.addItem(create_status_icon(option), option)

            self.status.setCurrentText(status)

        finally:
            self.status.blockSignals(previous)

    def _change_status(self, status: str) -> None:
        """Request a presence update or change the preview status.

        Args:
            status: Presence selected by the user.
        """
        if not self._authenticated:
            self.statusBar().showMessage(f"Preview mode | {status}")
            return

        if self._status_pending or status == self._confirmed_status:
            return

        if status not in STATUS_COLORS or status == "Offline":
            return

        self._status_pending = True
        self.status.setEnabled(False)

        self.statusBar().showMessage("Updating status...")
        self.status_change_requested.emit(status)

    def _open_contact(self, item: QTreeWidgetItem, column: int) -> None:
        """Request a conversation with the selected contact.

        Args:
            item: Selected contact tree item.
            column: Activated item column.
        """
        if not self._authenticated:
            return

        contact_id = item.data(column, USER_ID_ROLE)

        if isinstance(contact_id, str):
            self.conversation_requested.emit(contact_id)

    def _open_selected_contact(self) -> None:
        """Request a conversation with the selected tree item."""
        item = self.contacts.currentItem()

        if item is not None:
            self._open_contact(item, 0)

    def _show_feature_notice(self) -> None:
        """Display a notice for an upcoming feature."""
        QMessageBox.information(
            self, "Coming Soon",
            "This feature will be available in a future version.",
        )

    def _show_about(self) -> None:
        """Display information about Port2K."""
        QMessageBox.about(
            self, "About Port2K",
            "Port2K v0.1.1\n\n"
            "Good times never go offline.\n"
            "The internet grew up. We didn't have to.",
        )

    def set_request_count(self, count: int) -> None:
        """Update the incoming friend request notification.

        Args:
            count: Number of pending incoming requests.
        """
        text = f"Friend Requests ({count})" if count else "Friend Requests"

        self.requests_button.setText(text)
        self.requests_button.setVisible(count > 0)
        self.requests_action.setText(text)

    def set_profile(self, user: dict[str, str]) -> None:
        """Display an authenticated user profile.

        Args:
            user: Authenticated user profile.
        """
        self._authenticated = True
        self._status_pending = False
        self._confirmed_status = user["status"]

        self.setWindowTitle("Port2K Messenger")
        self.update_profile_display(user)
        self.avatar_button.setEnabled(True)

        self._configure_status(self._confirmed_status)
        self.status.setEnabled(True)

        self._confirmed_message = user.get("status_message", "")
        self._message_pending = False

        self.status_message.setText(self._confirmed_message)
        self.status_message.setEnabled(True)

        self.clear_friends()
        self.set_request_count(0)

        self.statusBar().showMessage(
            f"Connected | {self._confirmed_status}",
        )

    def show_preview(self) -> None:
        """Display demonstration contacts without authentication."""
        self._authenticated = False
        self._status_pending = False
        self._confirmed_status = "Offline"

        self.setWindowTitle("Port2K Messenger - Preview")
        self.avatar_button.setIcon(QIcon(avatar_pixmap("", 64)))
        self.avatar_button.setEnabled(False)

        self.display_name.setText("Guest")
        self.display_name.setToolTip("")

        self._configure_status("Offline")
        self.status.setEnabled(True)

        self._confirmed_message = ""
        self._message_pending = False

        self.status_message.clear()
        self.status_message.setEnabled(True)

        self._friends = None
        self.contacts.clear()
        self.search.clear()

        self.set_request_count(0)
        self._populate_preview_contacts()

        self.statusBar().showMessage("Preview mode | Demo contacts")

    def clear_friends(self) -> None:
        """Remove the current account's contacts."""
        self._friends = None
        self._unread_counts.clear()
        self.contacts.clear()
        self.search.clear()

        group = self._add_group("Friends")
        group.setExpanded(True)

    def set_friends(
        self, friends: list[dict[str, str]], force: bool = False,
    ) -> None:
        """Display friends while preserving the contact tree state.

        Args:
            friends: Current accepted friends and presence statuses.
            force: Whether to rebuild unchanged contact items.
        """
        if not force and self._friends == friends:
            return

        current_item = self.contacts.currentItem()
        selected_id = None

        if current_item is not None:
            selected_id = current_item.data(0, USER_ID_ROLE)

        previous_group = self.contacts.topLevelItem(0)
        expanded = (
            previous_group.isExpanded()
            if previous_group is not None else True
        )

        scrollbar = self.contacts.verticalScrollBar()
        scroll_position = scrollbar.value()

        self._friends = [friend.copy() for friend in friends]

        online_count = sum(
            friend["status"] != "Offline"
            for friend in friends
        )

        ordered = sorted(
            friends,
            key=lambda friend: (
                friend["status"] == "Offline",
                friend["display_name"].casefold(),
                friend["username"].casefold(),
            ),
        )

        self.contacts.clear()

        group = self._add_group(
            f"Friends ({online_count}/{len(friends)})"
        )

        selected_item = None

        for friend in ordered:
            item = self._add_friend(group, friend)

            if friend["user_id"] == selected_id:
                selected_item = item

        group.setExpanded(expanded)
        self._filter_contacts(self.search.text())

        if selected_item is not None:
            self.contacts.setCurrentItem(selected_item)

        scrollbar.setValue(scroll_position)

    def set_confirmed_status(self, status: str) -> None:
        """Display the presence status confirmed by the server.

        Args:
            status: Confirmed presence status.
        """
        self._confirmed_status = status
        self._status_pending = False

        self._configure_status(status)
        self.status.setEnabled(self._authenticated)

        self.statusBar().showMessage(f"Connected | {status}")

    def show_status_error(self, message: str) -> None:
        """Restore the previous status after a rejected request.

        Args:
            message: Error returned by the server.
        """
        self.set_confirmed_status(self._confirmed_status)
        self.statusBar().showMessage(message)

    def reset_status(self) -> None:
        """Reset presence controls after ending the current session."""
        self._authenticated = False
        self._status_pending = False
        self._confirmed_status = "Offline"

        self._configure_status("Offline")
        self.status.setEnabled(False)
        self._confirmed_message = ""
        self._message_pending = False

        self.status_message.clear()
        self.status_message.setEnabled(False)

        self.avatar_button.setIcon(QIcon(avatar_pixmap("", 64)))
        self.avatar_button.setEnabled(False)

        self.statusBar().showMessage("Not connected")

    def _submit_status_message(self) -> None:
        """Submit the edited personal status message."""
        if self._message_pending:
            return

        message = self.status_message.text().strip()

        if not self._authenticated:
            self.statusBar().showMessage("Preview message updated.")
            return

        if message == self._confirmed_message:
            self.status_message.setText(message)
            return

        self._message_pending = True
        self.status_message.setEnabled(False)

        self.statusBar().showMessage("Saving status message...")
        self.status_message_requested.emit(message)

    def set_confirmed_message(self, message: str) -> None:
        """Display the personal message confirmed by the server.

        Args:
            message: Confirmed personal status message.
        """
        self._confirmed_message = message
        self._message_pending = False

        self.status_message.setText(message)
        self.status_message.setEnabled(self._authenticated)

        self.statusBar().showMessage("Status message saved.", 3000)

    def show_status_message_error(self, message: str) -> None:
        """Restore the previous message after a rejected request.

        Args:
            message: Error returned by the server.
        """
        self._message_pending = False
        self.status_message.setText(self._confirmed_message)
        self.status_message.setEnabled(self._authenticated)

        self.statusBar().showMessage(message)

    def update_profile_display(self, user: dict[str, str]) -> None:
        """Update the current account's public profile display.

        Args:
            user: Authenticated user profile.
        """
        self.display_name.setText(user["display_name"])
        self.display_name.setToolTip(user["username"])

        self.avatar_button.setIcon(QIcon(
            avatar_pixmap(user.get("avatar", ""), 64)
        ))

    def _show_contact_menu(self, position: QPoint) -> None:
        """Display actions for the selected authenticated contact.

        Args:
            position: Context menu position in the contact tree.
        """
        if not self._authenticated:
            return

        item = self.contacts.itemAt(position)

        if item is None:
            return

        contact_id = item.data(0, USER_ID_ROLE)

        if not isinstance(contact_id, str):
            return

        friend = next(
            (
                contact.copy()
                for contact in self._friends or []
                if contact["user_id"] == contact_id
            ),
            None,
        )

        if friend is None:
            return

        menu = QMenu(self)

        message_action = menu.addAction("Send Message")
        profile_action = menu.addAction("View Profile")

        menu.addSeparator()

        remove_action = menu.addAction("Remove Contact")
        block_action = menu.addAction("Block Contact")

        selected = menu.exec(
            self.contacts.viewport().mapToGlobal(position),
        )

        if selected == message_action:
            self.conversation_requested.emit(contact_id)

        elif selected == profile_action:
            self._show_contact_profile(friend)

        elif selected == remove_action:
            self._confirm_contact_operation(
                "remove_contact", friend,
            )

        elif selected == block_action:
            self._confirm_contact_operation(
                "block_contact", friend,
            )

    def _show_contact_profile(self, friend: dict[str, str]) -> None:
        """Display the selected contact's public profile.

        Args:
            friend: Public profile of the selected contact.
        """
        dialog = QMessageBox(self)
        dialog.setWindowTitle("Contact Profile")
        dialog.setTextFormat(Qt.TextFormat.PlainText)

        dialog.setIconPixmap(
            avatar_pixmap(friend.get("avatar", ""), 96),
        )

        dialog.setText(friend["display_name"])

        details = (
            f"Port2K ID: {friend['username']}\n"
            f"Status: {friend['status']}"
        )

        message = friend.get("status_message", "")

        if message:
            details += f"\n\n{message}"

        dialog.setInformativeText(details)
        dialog.setStandardButtons(QMessageBox.StandardButton.Ok)
        dialog.exec()

    def _confirm_contact_operation(
        self, operation: str, friend: dict[str, str],
    ) -> None:
        """Confirm removal or blocking of a selected contact.

        Args:
            operation: Requested contact management operation.
            friend: Public profile of the selected contact.
        """
        username = friend["username"]

        if operation == "remove_contact":
            title = "Remove Contact"
            text = (
                f"Remove {username} from your contacts?\n\n"
                "You can add each other again later."
            )
        else:
            title = "Block Contact"
            text = (
                f"Block {username}?\n\n"
                "This removes the friendship and prevents "
                "new friend requests."
            )

        answer = QMessageBox.question(
            self, title, text,
            QMessageBox.StandardButton.Yes
            | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )

        if (
            answer == QMessageBox.StandardButton.Yes
            and self._authenticated
        ):
            self.contact_operation_requested.emit(
                operation, friend["user_id"],
            )

    def update_unread(
        self, contact_id: str, clear: bool = False,
    ) -> None:
        """Update unread messages for a contact.

        Args:
            contact_id: Permanent identifier of the sender.
            clear: Whether to remove the unread indicator.
        """
        if clear:
            self._unread_counts.pop(contact_id, None)
        else:
            self._unread_counts[contact_id] = (
                self._unread_counts.get(contact_id, 0) + 1
            )

        if self._friends is not None:
            self.set_friends(self._friends, force=True)

        total = sum(self._unread_counts.values())

        if total:
            self.statusBar().showMessage(f"{total} unread messages")
        else:
            self.statusBar().clearMessage()
