"""Execute Port2K network operations outside the graphical thread."""

from PySide6.QtCore import QObject, QTimer, Signal, Slot

from client.network import MessengerClient, RequestError

HEARTBEAT_INTERVAL = 10000


class NetworkWorker(QObject):
    """Handle account requests through a dedicated network client.

    Signals:
        login_succeeded: Emit the authenticated user profile.
        signup_succeeded: Emit the newly registered username.
        logout_succeeded: Notify the GUI that the session ended.
        failed: Emit the failed operation and its error message.
        connection_lost: Notify the GUI of a lost connection.
    """

    login_succeeded = Signal(dict)
    signup_succeeded = Signal(str)
    logout_succeeded = Signal()
    failed = Signal(str, str)
    connection_lost = Signal()

    def __init__(self) -> None:
        """Initialize the worker and its network client."""
        super().__init__()
        self._client = MessengerClient()

        self._heartbeat = QTimer(self)
        self._heartbeat.setInterval(HEARTBEAT_INTERVAL)
        self._heartbeat.timeout.connect(self._check_connection)

    @Slot(str, str, bool)
    def login(self, username: str, password: str, invisible: bool) -> None:
        """Authenticate through the Port2K server.

        Args:
            username: Account username.
            password: Account password.
            invisible: Requested invisible presence.
        """
        try:
            self._client.connect()
            user = self._client.login(username, password, invisible)
        except RequestError as error:
            self._client.disconnect()
            self.failed.emit("login", str(error))
            return
        except (OSError, ValueError):
            self._client.disconnect()
            self.failed.emit("login", "Unable to connect to the server.")
            return

        self._heartbeat.start()
        self.login_succeeded.emit(user)

    @Slot(dict)
    def signup(self, account: dict[str, str]) -> None:
        """Create an account through the Port2K server.

        Args:
            account: Validated account registration data.
        """
        try:
            self._client.connect()
            self._client.signup(**account)
        except RequestError as error:
            self.failed.emit("signup", str(error))
            return
        except (OSError, ValueError):
            self.failed.emit("signup", "Unable to contact the server.")
            return
        finally:
            self._client.disconnect()

        self.signup_succeeded.emit(account["username"])

    @Slot()
    def _check_connection(self) -> None:
        """Check server responsiveness and report connection loss."""
        try:
            if self._client.ping():
                return
        except (OSError, ValueError):
            pass

        self._heartbeat.stop()
        self._client.disconnect()
        self.connection_lost.emit()

    @Slot()
    def logout(self) -> None:
        """End the account session and disconnect from the server."""
        self._heartbeat.stop()

        try:
            if self._client.user is not None:
                self._client.logout()
        except (OSError, ValueError):
            pass
        finally:
            self._client.disconnect()

        self.logout_succeeded.emit()

    @Slot()
    def close(self) -> None:
        """Release connection resources before the thread terminates."""
        self._heartbeat.stop()
        self._client.disconnect()
