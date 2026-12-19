"""Provide profile editing and avatar preview controls."""

import base64
import binascii
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from client.gui.theme import ICON_PATH
from shared.avatar import (
    MAX_ENCODED_LENGTH,
    AvatarError,
    prepare_avatar,
)


def avatar_pixmap(avatar: str, size: int = 96) -> QPixmap:
    """Create a scaled avatar or the default Port2K image.

    Args:
        avatar: Base64-encoded PNG image.
        size: Maximum image dimensions in pixels.

    Returns:
        Scaled profile image.
    """
    pixmap = QPixmap()

    if avatar and len(avatar) <= MAX_ENCODED_LENGTH:
        try:
            data = base64.b64decode(avatar, validate=True)
            pixmap.loadFromData(data, "PNG")
        except (ValueError, binascii.Error):
            pass

    if pixmap.isNull():
        pixmap = QPixmap(str(ICON_PATH))

    return pixmap.scaled(
        size, size,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )


class ProfileDialog(QDialog):
    """Allow users to edit their public account profile.

    Signals:
        save_requested: Emit the display name and selected avatar.
    """

    save_requested = Signal(str, str)

    def __init__(self, parent: QWidget | None = None) -> None:
        """Initialize the profile editor.

        Args:
            parent: Optional parent window.
        """
        super().__init__(parent)

        self._avatar = ""
        self._busy = False

        self.setWindowTitle("Port2K - Edit My Profile")
        self.setMinimumSize(360, 420)
        self.resize(360, 420)

        self._build_ui()

    def _build_ui(self) -> None:
        """Create and arrange the profile editor controls."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(10)

        heading = QLabel("Edit My Profile")
        heading.setObjectName("heading")
        heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(heading)

        self.preview = QLabel()
        self.preview.setFixedSize(110, 110)
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setObjectName("profileAvatar")

        layout.addWidget(
            self.preview, 0, Qt.AlignmentFlag.AlignCenter,
        )

        picture_controls = QHBoxLayout()

        self.choose_button = QPushButton("Change Picture...")
        self.choose_button.clicked.connect(self._choose_avatar)

        self.remove_button = QPushButton("Remove")
        self.remove_button.clicked.connect(self._remove_avatar)

        picture_controls.addWidget(self.choose_button)
        picture_controls.addWidget(self.remove_button)

        layout.addLayout(picture_controls)

        layout.addWidget(QLabel("Port2K ID:"))

        self.username = QLineEdit()
        self.username.setReadOnly(True)
        layout.addWidget(self.username)

        layout.addWidget(QLabel("Display name:"))

        self.display_name = QLineEdit()
        self.display_name.setMaxLength(64)
        layout.addWidget(self.display_name)

        self.feedback = QLabel()
        self.feedback.setObjectName("errorText")
        self.feedback.setTextFormat(Qt.TextFormat.PlainText)
        self.feedback.setWordWrap(True)
        layout.addWidget(self.feedback)

        controls = QHBoxLayout()

        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.clicked.connect(self.reject)

        self.save_button = QPushButton("Save")
        self.save_button.setObjectName("primaryButton")
        self.save_button.clicked.connect(self._submit)

        controls.addWidget(self.cancel_button)
        controls.addWidget(self.save_button)

        layout.addLayout(controls)

    def load_profile(self, user: dict[str, str]) -> None:
        """Load the authenticated user's current public profile.

        Args:
            user: Authenticated user profile.
        """
        self.set_busy(False)

        self.username.setText(user["username"])
        self.display_name.setText(user["display_name"])

        self._avatar = user.get("avatar", "")

        self.feedback.clear()
        self._refresh_avatar()

    def _refresh_avatar(self) -> None:
        """Refresh the selected profile image preview."""
        self.preview.setPixmap(avatar_pixmap(self._avatar))
        self.remove_button.setEnabled(
            bool(self._avatar) and not self._busy,
        )

    def _choose_avatar(self) -> None:
        """Open an image picker and prepare the selected avatar."""
        filename, _ = QFileDialog.getOpenFileName(
            self,
            "Choose Your Profile Picture",
            "",
            "Images (*.png *.jpg *.jpeg *.webp)",
        )

        if not filename:
            return

        try:
            self._avatar = prepare_avatar(Path(filename))
        except AvatarError as error:
            self.feedback.setText(str(error))
            return

        self.feedback.clear()
        self._refresh_avatar()

    def _remove_avatar(self) -> None:
        """Restore the default Port2K profile picture."""
        self._avatar = ""
        self.feedback.clear()
        self._refresh_avatar()

    def _submit(self) -> None:
        """Validate the profile form and request an update."""
        if self._busy:
            return

        name = self.display_name.text().strip()

        if not name or not name.isprintable():
            self.feedback.setText("Enter a valid display name.")
            return

        self.feedback.clear()
        self.set_busy(True)

        self.save_requested.emit(name, self._avatar)

    def set_busy(self, busy: bool) -> None:
        """Enable or disable editing during a network operation.

        Args:
            busy: Whether a profile request is pending.
        """
        self._busy = busy

        self.display_name.setEnabled(not busy)
        self.choose_button.setEnabled(not busy)
        self.save_button.setEnabled(not busy)
        self.cancel_button.setEnabled(not busy)

        self.remove_button.setEnabled(
            not busy and bool(self._avatar),
        )

        self.save_button.setText("Saving..." if busy else "Save")

    def show_error(self, message: str) -> None:
        """Display an unsuccessful profile update.

        Args:
            message: Error returned by the server.
        """
        self.set_busy(False)
        self.feedback.setText(message)

    def reject(self) -> None:
        """Prevent closing the editor during a pending update."""
        if not self._busy:
            super().reject()
