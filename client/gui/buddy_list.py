"""Provide the main Port2K buddy list and contact preview."""

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStyle,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from client.gui.theme import ICON_PATH, create_logo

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
        status: Contact presence status.
        size: Icon size in pixels.

    Returns:
        Icon containing a colored presence indicator.
    """
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    color = QColor(STATUS_COLORS.get(status, "#AAAAAA"))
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


class BuddyListWindow(QMainWindow):
    """Display the messenger profile, activities and contact groups.

    Signals:
        logout_requested: Request a return to the sign-in window.
        add_contact_requested: Request the contact discovery dialog.
        friend_requests_requested: Request the friendship dialog.
    """

    logout_requested = Signal()
    add_contact_requested = Signal()
    friend_requests_requested = Signal()

    def __init__(self) -> None:
        """Initialize the buddy list window."""
        super().__init__()

        self._friends: list[dict[str, str]] | None = None

        self.setObjectName("buddyWindow")
        self.setWindowTitle("Port2K Messenger - Preview")
        self.setMinimumSize(320, 600)
        self.resize(350, 720)

        self._build_ui()

    def _build_ui(self) -> None:
        """Construct and arrange the main messenger components."""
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
        """Create the user profile and presence controls.

        Returns:
            Widget containing the avatar and profile details.
        """
        panel = QWidget()
        layout = QHBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        avatar = QLabel()
        avatar.setObjectName("profileAvatar")
        avatar.setFixedSize(72, 72)
        avatar.setAlignment(Qt.AlignmentFlag.AlignCenter)

        pixmap = QPixmap(str(ICON_PATH))

        if not pixmap.isNull():
            avatar.setPixmap(pixmap.scaled(
                64, 64,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            ))
        else:
            avatar.setText("Guest")

        layout.addWidget(avatar)

        profile = QVBoxLayout()
        profile.setSpacing(4)

        self.display_name = QLabel("Guest")
        self.display_name.setTextFormat(Qt.TextFormat.PlainText)
        self.display_name.setObjectName("profileName")

        self.status = QComboBox()
        self.status.setObjectName("presenceCombo")

        for status in STATUS_COLORS:
            self.status.addItem(create_status_icon(status), status)

        self.status.setCurrentText("Offline")
        self.status.currentTextChanged.connect(self._change_status)

        self.status_message = QLineEdit()
        self.status_message.setObjectName("personalMessage")
        self.status_message.setPlaceholderText("Share a status message...")
        self.status_message.setMaxLength(100)

        profile.addWidget(self.display_name)
        profile.addWidget(self.status)
        profile.addWidget(self.status_message)

        layout.addLayout(profile, 1)

        return panel

    def _create_toolbar(self) -> QWidget:
        """Create the messenger activity toolbar.

        Returns:
            Widget containing activity buttons.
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
                Qt.ToolButtonStyle.ToolButtonTextUnderIcon
            )

            if name == "Add":
                button.setToolTip("Add a Contact")
                button.clicked.connect(self.add_contact_requested.emit)
            else:
                button.setToolTip(f"{name} - coming soon")
                button.clicked.connect(self._show_feature_notice)

            layout.addWidget(button, 1)

        return toolbar

    def _create_contacts(self) -> QTreeWidget:
        """Create the contact tree and populate preview contacts.

        Returns:
            Tree widget containing expandable contact groups.
        """
        self.contacts = QTreeWidget()
        self.contacts.setObjectName("contactTree")
        self.contacts.setHeaderHidden(True)
        self.contacts.setIndentation(15)
        self.contacts.setIconSize(QSize(18, 18))
        self.contacts.setAnimated(True)

        self._populate_preview_contacts()

        self.contacts.itemDoubleClicked.connect(self._open_contact)

        return self.contacts

    def _populate_preview_contacts(self) -> None:
        """Populate the contact tree with demonstration contacts."""
        friends = self._add_group("Friends (3/5)")
        family = self._add_group("Family (1/2)")
        others = self._add_group("Other Contacts (0/1)")

        self._add_contact(friends, "Alpha", "Available", "Hey there!")
        self._add_contact(friends, "Bravo", "Available", "Listening to music")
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
        """Add a top-level contact group to the tree.

        Args:
            name: Display name of the contact group.

        Returns:
            Newly created group item.
        """
        group = QTreeWidgetItem(self.contacts, [name])

        font = QFont("Tahoma")
        font.setBold(True)

        group.setFont(0, font)
        group.setBackground(0, QColor("#E1EBD5"))
        group.setForeground(0, QColor("#205C42"))

        return group

    def _add_contact(
        self, group: QTreeWidgetItem, name: str,
        status: str, message: str = "",
    ) -> None:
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

    def _add_friend(
        self, group: QTreeWidgetItem, friend: dict[str, str],
    ) -> QTreeWidgetItem:
        """Add an accepted contact with public presence information.

        Args:
            group: Parent contact group.
            friend: Public friend profile returned by the server.

        Returns:
            Newly created friend item.
        """
        name = friend["display_name"]
        username = friend["username"]
        status = friend["status"]

        details = status

        if name.casefold() != username.casefold():
            details = f"{username} - {status}"

        item = QTreeWidgetItem(group, [f"{name}\n{details}"])

        item.setIcon(0, create_status_icon(status))
        item.setSizeHint(0, QSize(0, 42))
        item.setData(0, NAME_ROLE, name)
        item.setData(0, USERNAME_ROLE, username)
        item.setData(0, USER_ID_ROLE, friend["user_id"])
        item.setData(0, STATUS_ROLE, status)
        item.setData(
            0, FRIENDSHIP_ID_ROLE, friend["friendship_id"],
        )

        item.setToolTip(0, f"Port2K ID: {username}\nStatus: {status}")

        if status == "Offline":
            item.setForeground(0, QColor("#999999"))

        return item

    def _create_banner(self) -> QFrame:
        """Create the bottom Port2K promotional banner.

        Returns:
            Frame containing the logo and application slogan.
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
        """Create the messenger navigation and activity menus."""
        messenger = self.menuBar().addMenu("Messenger")
        messenger.addAction("Sign Out", self.logout_requested.emit)
        messenger.addSeparator()
        messenger.addAction("Exit", self.close)

        contacts = self.menuBar().addMenu("Contacts")
        contacts.addAction(
            "Add a Contact", self.add_contact_requested.emit,
        )

        self.requests_action = contacts.addAction(
            "Friend Requests", self.friend_requests_requested.emit,
        )

        contacts.addSeparator()
        contacts.addAction("Expand All", self.contacts.expandAll)
        contacts.addAction("Collapse All", self.contacts.collapseAll)

        actions = self.menuBar().addMenu("Actions")
        actions.addAction("Send Message", self._show_feature_notice)
        actions.addAction("Games", self._show_feature_notice)
        actions.addAction("Change Skin", self._show_feature_notice)

        help_menu = self.menuBar().addMenu("Help")
        help_menu.addAction("About Port2K", self._show_about)

    def _filter_contacts(self, query: str) -> None:
        """Filter contacts by display name or Port2K username.

        Args:
            query: Search text entered by the user.
        """
        query = query.strip().casefold()

        for index in range(self.contacts.topLevelItemCount()):
            group = self.contacts.topLevelItem(index)
            visible = False

            for child_index in range(group.childCount()):
                contact = group.child(child_index)

                name = str(contact.data(0, NAME_ROLE) or "")
                username = str(contact.data(0, USERNAME_ROLE) or "")

                matches = (
                    query in name.casefold()
                    or query in username.casefold()
                )

                contact.setHidden(not matches)
                visible = visible or matches

            group.setHidden(bool(query) and not visible)

            if query and visible:
                group.setExpanded(True)

    def _change_status(self, status: str) -> None:
        """Update the local presence preview.

        Args:
            status: Selected demonstration presence status.
        """
        self.statusBar().showMessage(f"Preview mode | {status}")

    def _open_contact(self, item: QTreeWidgetItem, column: int) -> None:
        """Handle a double-click on a contact.

        Args:
            item: Selected tree item.
            column: Clicked tree column.
        """
        name = item.data(column, NAME_ROLE)

        if not name:
            return

        QMessageBox.information(
            self, f"Chat with {name}",
            "Chat windows will be available in Phase 2.",
        )

    def _show_feature_notice(self) -> None:
        """Explain that the selected feature is not available yet."""
        QMessageBox.information(
            self, "Coming Soon",
            "This feature will be available in a future phase.",
        )

    def _show_about(self) -> None:
        """Display information about the Port2K messenger."""
        QMessageBox.about(
            self, "About Port2K",
            "Port2K v0.1.1\n\n"
            "Good times never go offline.\n"
            "The internet grew up. We didn't have to.",
        )

    def set_request_count(self, count: int) -> None:
        """Update the incoming friendship request notification.

        Args:
            count: Number of pending incoming requests.
        """
        text = f"Friend Requests ({count})" if count else "Friend Requests"

        self.requests_button.setText(text)
        self.requests_button.setVisible(count > 0)

        self.requests_action.setText(text)

    def set_profile(self, user: dict[str, str]) -> None:
        """Display the authenticated user's profile.

        Args:
            user: Profile received from the Port2K server.
        """
        self.setWindowTitle("Port2K Messenger")
        self.display_name.setText(user["display_name"])
        self.display_name.setToolTip(user["username"])

        self.status.setCurrentText(user["status"])
        self.status.setEnabled(False)

        self.status_message.clear()
        self.status_message.setEnabled(False)

        self.clear_friends()
        self.set_request_count(0)

        self.statusBar().showMessage(f"Connected | {user['status']}")

    def show_preview(self) -> None:
        """Restore the guest profile and demonstration contacts."""
        self.setWindowTitle("Port2K Messenger - Preview")

        self.display_name.setText("Guest")
        self.display_name.setToolTip("")

        self.status.setCurrentText("Offline")
        self.status.setEnabled(True)

        self.status_message.clear()
        self.status_message.setEnabled(True)

        self._friends = None
        self.contacts.clear()
        self.search.clear()
        self.set_request_count(0)
        self._populate_preview_contacts()

        self.statusBar().showMessage("Preview mode | Demo contacts")

    def clear_friends(self) -> None:
        """Remove cached contacts and reset the contact tree."""
        self._friends = None

        self.contacts.clear()
        self.search.clear()

        group = self._add_group("Friends")
        group.setExpanded(True)

    def set_friends(self, friends: list[dict[str, str]]) -> None:
        """Display accepted contacts with their current presence.

        Args:
            friends: Accepted contact profiles from the server.
        """
        if self._friends == friends:
            return

        current_item = self.contacts.currentItem()

        selected_id = (
            current_item.data(0, USER_ID_ROLE)
            if current_item is not None else None
        )

        previous_group = self.contacts.topLevelItem(0)

        expanded = (
            previous_group.isExpanded()
            if previous_group is not None else True
        )

        scroll_position = self.contacts.verticalScrollBar().value()

        self._friends = [friend.copy() for friend in friends]

        online_count = sum(
            friend["status"] != "Offline"
            for friend in friends
        )

        ordered_friends = sorted(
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

        for friend in ordered_friends:
            item = self._add_friend(group, friend)

            if friend["user_id"] == selected_id:
                selected_item = item

        group.setExpanded(expanded)

        self._filter_contacts(self.search.text())

        if selected_item is not None:
            self.contacts.setCurrentItem(selected_item)

        self.contacts.verticalScrollBar().setValue(scroll_position)
