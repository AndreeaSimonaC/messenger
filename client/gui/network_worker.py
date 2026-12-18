"""Execute Port2K network operations outside the graphical thread."""

from PySide6.QtCore import QObject, Signal, Slot

from client.network import MessengerClient, RequestError


class NetworkWorker(QObject):
    """Handle account requests through a dedicated network client.

    Signals:
        login_succeeded: Emit the authenticated user profile.
        signup_succeeded: Emit the newly registered username.
        logout_succeeded: Notify the GUI that the session ended.
        failed: Emit the failed operation and its error message.
    """

    login_succeeded = Signal(dict)
    signup_succeeded = Signal(str)
    logout_succeeded = Signal()
    failed = Signal(str, str)

    def __init__(self) -> None:
        """Initialize the worker and its network client."""
        super().__init__()
        self._client = MessengerClient()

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
    def logout(self) -> None:
        """End the account session and disconnect from the server."""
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
        self._client.disconnect()
