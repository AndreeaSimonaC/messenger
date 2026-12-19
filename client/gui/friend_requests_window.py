"""Provide the Port2K incoming friendship requests dialog."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class FriendRequestsWindow(QDialog):
    """Display incoming requests and allow recipient responses.

    Signals:
        refresh_requested: Request an updated list of requests.
        response_requested: Emit friendship ID and decision.
    """

    refresh_requested = Signal()
    response_requested = Signal(str, bool)

    def __init__(self, parent: QWidget | None = None) -> None:
        """Initialize the friendship requests dialog.

        Args:
            parent: Optional parent window.
        """
        super().__init__(parent)

        self._busy = False

        self.setWindowTitle("Friend Requests - Port2K")
        self.setMinimumSize(350, 380)
        self.resize(350, 410)
        self.setModal(True)

        self._build_ui()

    def _build_ui(self) -> None:
        """Create and arrange the friendship request widgets."""
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(10)

        heading = QLabel("Incoming Friend Requests")
        heading.setObjectName("heading")
        heading.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.summary = QLabel("No pending friend requests.")
        self.summary.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.summary.setObjectName("subtitle")

        layout.addWidget(heading)
        layout.addWidget(self.summary)

        self.requests = QListWidget()
        self.requests.setObjectName("friendRequestList")
        self.requests.itemSelectionChanged.connect(
            self._update_buttons,
        )

        layout.addWidget(self.requests, 1)

        self.feedback = QLabel("")
        self.feedback.setObjectName("errorText")
        self.feedback.setTextFormat(Qt.TextFormat.PlainText)
        self.feedback.setWordWrap(True)

        layout.addWidget(self.feedback)

        self.accept_button = QPushButton("Accept")
        self.accept_button.setObjectName("primaryButton")
        self.accept_button.clicked.connect(self._accept_request)

        self.decline_button = QPushButton("Decline")
        self.decline_button.clicked.connect(self._decline_request)

        response_buttons = QHBoxLayout()
        response_buttons.addWidget(self.accept_button)
        response_buttons.addWidget(self.decline_button)

        layout.addLayout(response_buttons)

        self.refresh_button = QPushButton("Refresh")
        self.refresh_button.clicked.connect(
            self.refresh_requested.emit,
        )

        self.close_button = QPushButton("Close")
        self.close_button.clicked.connect(self.reject)

        navigation_buttons = QHBoxLayout()
        navigation_buttons.addWidget(self.refresh_button)
        navigation_buttons.addWidget(self.close_button)

        layout.addLayout(navigation_buttons)

        self._update_buttons()

    def _selected_id(self) -> str:
        """Retrieve the identifier of the currently selected request.

        Returns:
            Selected friendship identifier or an empty string.
        """
        item = self.requests.currentItem()

        if item is None:
            return ""

        return str(item.data(Qt.ItemDataRole.UserRole))

    def _update_buttons(self) -> None:
        """Update response buttons according to the selection."""
        enabled = not self._busy and bool(self._selected_id())

        self.accept_button.setEnabled(enabled)
        self.decline_button.setEnabled(enabled)

    def _accept_request(self) -> None:
        """Accept the selected friendship request."""
        self._submit_response(True)

    def _decline_request(self) -> None:
        """Decline the selected friendship request."""
        self._submit_response(False)

    def _submit_response(self, accepted: bool) -> None:
        """Send a response for the currently selected request.

        Args:
            accepted: True to accept or False to decline.
        """
        friendship_id = self._selected_id()

        if self._busy or not friendship_id:
            return

        self.feedback.setText("Processing friend request...")
        self.set_busy(True)

        self.response_requested.emit(friendship_id, accepted)

    def set_busy(self, busy: bool) -> None:
        """Enable or disable controls during request processing.

        Args:
            busy: Whether a response operation is in progress.
        """
        self._busy = busy

        self.requests.setEnabled(not busy)
        self.refresh_button.setEnabled(not busy)
        self.close_button.setEnabled(not busy)

        self._update_buttons()

    def set_requests(self, requests: list[dict[str, str]]) -> None:
        """Display pending requests and preserve the selection.

        Args:
            requests: Incoming requests returned by the server.
        """
        selected_id = self._selected_id()

        self.requests.clear()

        selected_item = None

        for request in requests:
            item = QListWidgetItem(
                f"{request['display_name']}\n"
                f"Port2K ID: {request['username']}"
            )

            item.setData(
                Qt.ItemDataRole.UserRole,
                request["friendship_id"],
            )

            self.requests.addItem(item)

            if request["friendship_id"] == selected_id:
                selected_item = item

        if selected_item is not None:
            self.requests.setCurrentItem(selected_item)
        elif self.requests.count():
            self.requests.setCurrentRow(0)

        count = len(requests)

        if count:
            self.summary.setText(f"Pending friend requests: {count}")
        else:
            self.summary.setText("No pending friend requests.")

        self._update_buttons()

    def show_response(self, accepted: bool) -> None:
        """Confirm the successful processing of a request.

        Args:
            accepted: Whether the request was accepted.
        """
        message = (
            "Friend request accepted!"
            if accepted else "Friend request declined."
        )

        self.feedback.setText(message)
        self.set_busy(False)

    def show_error(self, message: str) -> None:
        """Display a failed friendship response.

        Args:
            message: Error message returned by the server.
        """
        self.feedback.setText(message)
        self.set_busy(False)

    def show_refresh_error(self, message: str) -> None:
        """Display an unsuccessful request list refresh.

        Args:
            message: Error message returned by the server.
        """
        if not self._busy:
            self.feedback.setText(message)

    def reset(self) -> None:
        """Clear pending requests and restore the initial state."""
        self.set_busy(False)
        self.set_requests([])
        self.feedback.clear()

    def reject(self) -> None:
        """Prevent closing the dialog during request processing."""
        if not self._busy:
            super().reject()
