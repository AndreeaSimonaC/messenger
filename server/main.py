"""Run a multi-client TLS server using one thread per connection."""

import argparse
import logging
import select
import socket
import sqlite3
import ssl
import threading
from time import monotonic

from argon2.exceptions import HashingError

from server.auth import AuthenticationError, AuthService
from server.client_registry import ClientRegistry
from server.contacts import ContactError, ContactService
from server.database import Database
from server.login_limiter import LoginLimiter
from server.messaging import MessagingError, route_message
from server.session_registry import SessionRegistry
from shared.encrypted_message import validate_encrypted_message
from shared.message_validation import validate_identifier
from shared.protocol import receive_message, send_message
from shared.tls import create_server_context

HOST = "127.0.0.1"
PORT = 5050
IDLE_TIMEOUT = 35.0
EVENT_CHECK_INTERVAL = 0.1
EVENT_BATCH_SIZE = 16
LOGGER = logging.getLogger(__name__)


def _read_text(message: dict[str, object], field: str) -> str:
    """Extract a valid text field from a request.

    Args:
        message: Received client request.
        field: Required field name.

    Returns:
        Valid text value.

    Raises:
        AuthenticationError: If the field is invalid or missing.
    """
    value = message.get(field)

    if not isinstance(value, str):
        raise AuthenticationError(f"Invalid field: {field}.")

    try:
        value.encode("utf-8")
    except UnicodeError as error:
        raise AuthenticationError(f"Invalid field: {field}.") from error

    return value


def _process_auth_request(
    message: dict[str, object],
    auth: AuthService,
    session: dict[str, str],
    sessions: SessionRegistry,
    client_id: str,
    limiter: LoginLimiter,
) -> dict[str, object]:
    """Process account requests and update the current session.

    Args:
        message: Received client request.
        auth: Shared authentication service.
        session: Current authenticated user data.
        sessions: Shared registry of authenticated accounts.
        client_id: Temporary identifier of the current connection.
        limiter: Shared authentication attempt limiter.

    Returns:
        Server response.

    Raises:
        AuthenticationError: If the request is invalid or rejected.
    """
    message_type = message.get("type")

    if message_type == "signup":
        if session:
            raise AuthenticationError("Already signed in.")

        user_id = auth.register(
            _read_text(message, "username"),
            _read_text(message, "display_name"),
            _read_text(message, "email"),
            _read_text(message, "password"),
        )

        return {"type": "signup_success", "user_id": user_id}

    if message_type == "login":
        if session:
            raise AuthenticationError("Already signed in.")

        invisible = message.get("invisible", False)

        if not isinstance(invisible, bool):
            raise AuthenticationError("Invalid presence status.")

        username = _read_text(message, "username").strip()
        password = _read_text(message, "password")

        if not 3 <= len(username) <= 32:
            raise AuthenticationError("Invalid username or password.")

        if not limiter.allow_attempt(username):
            raise AuthenticationError(
                "Too many login attempts. Please try again later."
            )

        user = auth.authenticate(username, password)
        limiter.reset(username)
        profile = auth.get_profile(user["user_id"])

        user["status"] = "Invisible" if invisible else "Available"

        if not sessions.register(client_id, user):
            raise AuthenticationError("This account is already signed in.")

        session.update(user)

        return {
            "type": "login_success",
            "user": {**profile, "status": session["status"]},
        }

    if message_type == "set_status":
        if not session:
            raise AuthenticationError("Not signed in.")

        status = _read_text(message, "status")

        if status not in (
            "Available", "Busy", "Away", "Invisible",
        ):
            raise AuthenticationError("Invalid presence status.")

        if not sessions.update_status(
            session["user_id"], client_id, status,
        ):
            raise AuthenticationError("Unable to update presence.")

        session["status"] = status

        return {
            "type": "status_success",
            "status": status,
        }

    if message_type == "update_profile":
        if not session:
            raise AuthenticationError("Not signed in.")

        profile = auth.update_profile(
            session["user_id"],
            _read_text(message, "display_name"),
            _read_text(message, "avatar"),
        )

        session["display_name"] = profile["display_name"]

        if not sessions.update_display_name(
            session["user_id"], client_id, profile["display_name"],
        ):
            raise AuthenticationError("Unable to update session.")

        return {
            "type": "profile_success",
            "profile": profile,
        }

    if message_type == "set_status_message":
        if not session:
            raise AuthenticationError("Not signed in.")

        status_message = auth.set_status_message(
            session["user_id"], _read_text(message, "status_message"),
        )

        return {
            "type": "status_message_success",
            "status_message": status_message,
        }

    if message_type == "logout":
        if not session:
            raise AuthenticationError("Not signed in.")

        sessions.unregister(session["user_id"], client_id)
        session.clear()
        return {"type": "logout_success"}

    raise AuthenticationError("Unsupported request.")


def _process_contact_request(
    message: dict[str, object],
    contacts: ContactService,
    session: dict[str, str],
) -> dict[str, object]:
    """Process authenticated contact operations.

    Args:
        message: Received client request.
        contacts: Shared contact management service.
        session: Current authenticated user data.

    Returns:
        Server response.

    Raises:
        AuthenticationError: If the client is not signed in.
        ContactError: If the contact operation is rejected.
    """
    if not session:
        raise AuthenticationError("Not signed in.")

    user_id = session["user_id"]
    message_type = message.get("type")

    if message_type == "search_user":
        user = contacts.search_user(
            user_id, _read_text(message, "username"),
        )

        return {"type": "search_user_success", "user": user}

    if message_type == "add_contact":
        friendship_id = contacts.send_friend_request(
            user_id, _read_text(message, "receiver_id"),
        )

        return {
            "type": "add_contact_success",
            "friendship_id": friendship_id,
        }

    if message_type == "get_friend_requests":
        requests = contacts.get_pending_requests(user_id)

        return {
            "type": "friend_requests_success",
            "requests": requests,
        }

    if message_type == "respond_friend_request":
        accepted = message.get("accepted")

        if not isinstance(accepted, bool):
            raise ContactError("Invalid friendship response.")

        contacts.respond_to_request(
            user_id,
            _read_text(message, "friendship_id"),
            accepted,
        )

        return {"type": "respond_friend_request_success"}

    if message_type == "get_friends":
        friends = contacts.get_friends_with_presence(user_id)

        return {
            "type": "friends_success",
            "friends": friends,
        }

    if message_type == "remove_contact":
        contacts.remove_contact(
            user_id, _read_text(message, "contact_id"),
        )

        return {"type": "remove_contact_success"}

    if message_type == "block_contact":
        contacts.block_contact(
            user_id, _read_text(message, "contact_id"),
        )

        return {"type": "block_contact_success"}

    if message_type == "unblock_contact":
        contacts.unblock_contact(
            user_id, _read_text(message, "contact_id"),
        )

        return {"type": "unblock_contact_success"}

    if message_type == "get_blocked_contacts":
        blocked = contacts.get_blocked_contacts(user_id)

        return {
            "type": "blocked_contacts_success",
            "contacts": blocked,
        }

    if message_type == "get_pending_messages":
        records = contacts.get_pending_messages(user_id)

        try:
            messages = [
                validate_encrypted_message(record)
                for record in records
            ]
        except ValueError as error:
            raise ContactError(
                "Invalid or legacy unencrypted pending message.",
            ) from error

        return {
            "type": "pending_messages_success",
            "messages": messages,
        }

    if message_type == "acknowledge_message":
        message_id = _read_text(message, "message_id")

        try:
            validate_identifier(message_id, "message ID")
        except ValueError as error:
            raise ContactError(str(error)) from error

        contacts.acknowledge_message(user_id, message_id)

        return {"type": "acknowledge_message_success"}

    if message_type == "register_public_keys":
        allowed_fields = {
            "type", "request_id",
            "exchange_key", "signing_key",
        }

        if set(message) - allowed_fields:
            raise ContactError("Unexpected public key fields.")

        contacts.register_public_keys(
            user_id,
            _read_text(message, "exchange_key"),
            _read_text(message, "signing_key"),
        )

        return {"type": "register_public_keys_success"}

    if message_type == "get_public_keys":
        allowed_fields = {
            "type", "request_id", "contact_id",
        }

        if set(message) - allowed_fields:
            raise ContactError("Unexpected public key fields.")

        keys = contacts.get_public_keys(
            user_id,
            _read_text(message, "contact_id"),
        )

        return {
            "type": "public_keys_success",
            "keys": keys,
        }

    raise ContactError("Unsupported contact request.")


def handle_client(connection: socket.socket, address: tuple[str, int],
                  registry: ClientRegistry, auth: AuthService,
                  tls_context: ssl.SSLContext,
                  sessions: SessionRegistry, limiter: LoginLimiter,
                  contacts: ContactService,
                  idle_timeout: float = IDLE_TIMEOUT) -> None:
    """Manage a secure client connection and process requests.

    Register the client, send its ID, process requests and remove
    the connection from the registry when it terminates.

    Args:
        connection: Connected TCP socket.
        address: Client IPv4 address and source port.
        registry: Shared registry of active client connections.
        auth: Shared authentication service.
        tls_context: Server-side TLS context.
        sessions: Shared registry of authenticated accounts.
        limiter: Shared authentication attempt limiter.
        contacts: Shared contact management service.
        idle_timeout: Maximum inactivity during socket operations.
    """
    try:
        connection.settimeout(5)
        connection = tls_context.wrap_socket(
            connection, server_side=True,
        )
        connection.settimeout(idle_timeout)
    except OSError:
        connection.close()
        LOGGER.warning("TLS connection rejected from %s", address)
        return

    session: dict[str, str] = {}

    with connection:
        client_id = registry.register(connection)

        try:
            LOGGER.info("Connected %s from %s; active=%d",
                        client_id, address, registry.count())

            send_message(connection, {
                "type": "welcome",
                "client_id": client_id,
            })

            deadline = monotonic() + idle_timeout

            while True:
                if monotonic() >= deadline:
                    raise TimeoutError("Client inactivity timeout.")

                for _ in range(EVENT_BATCH_SIZE):
                    event = registry.next_event(client_id)

                    if event is None:
                        break

                    if event.get("event") == "message_received":
                        data = event.get("data")

                        if (
                            not session
                            or not isinstance(data, dict)
                            or data.get("recipient_id")
                            != session.get("user_id")
                        ):
                            continue

                    send_message(connection, event)

                remaining = deadline - monotonic()

                if remaining <= 0:
                    raise TimeoutError("Client inactivity timeout.")

                if not connection.pending():
                    readable, _, _ = select.select(
                        [connection], [], [],
                        min(EVENT_CHECK_INTERVAL, remaining),
                    )

                    if not readable:
                        continue

                message = receive_message(connection)
                message_type = message.get("type")
                request_id = message.get("request_id")

                if "request_id" in message and (
                    not isinstance(request_id, str)
                    or not 1 <= len(request_id) <= 64
                ):
                    raise ValueError("Invalid request ID.")

                if message_type == "disconnect":
                    break
                if message_type == "ping":
                    response = {"type": "pong"}
                else:
                    try:
                        if message_type == "send_message":
                            if not session:
                                raise AuthenticationError(
                                    "Not signed in.",
                                )

                            allowed_fields = {
                                "type", "request_id",
                                "message_id", "recipient_id",
                                "timestamp", "content",
                            }

                            if set(message) - allowed_fields:
                                raise MessagingError(
                                    "Unexpected message fields.",
                                )

                            record = {
                                "message_id": _read_text(
                                    message, "message_id",
                                ),
                                "sender_id": session["user_id"],
                                "recipient_id": _read_text(
                                    message, "recipient_id",
                                ),
                                "timestamp": _read_text(
                                    message, "timestamp",
                                ),
                                "content": _read_text(
                                    message, "content",
                                ),
                            }

                            sent = route_message(
                                session["user_id"],
                                record,
                                contacts,
                                sessions,
                                registry,
                            )

                            response = {
                                "type": "message_success",
                                "message": sent,
                            }
                        elif message_type in (
                            "search_user", "add_contact",
                            "get_friend_requests",
                            "respond_friend_request",
                            "get_friends",
                            "remove_contact",
                            "block_contact",
                            "unblock_contact",
                            "get_blocked_contacts",
                            "get_pending_messages",
                            "acknowledge_message",
                            "register_public_keys",
                            "get_public_keys",
                        ):
                            response = _process_contact_request(
                                message, contacts, session,
                            )
                        else:
                            response = _process_auth_request(
                                message, auth, session, sessions,
                                client_id, limiter,
                            )
                    except (
                        AuthenticationError,
                        ContactError,
                        MessagingError,
                    ) as error:
                        response = {
                            "type": "error",
                            "message": str(error),
                        }
                    except (sqlite3.Error, HashingError):
                        LOGGER.error("Database operation failed.")
                        response = {
                            "type": "error",
                            "message": "Internal server error.",
                        }

                if request_id is not None:
                    response["request_id"] = request_id

                send_message(connection, response)
                deadline = monotonic() + idle_timeout

        except TimeoutError:
            LOGGER.info("Connection timed out: %s", client_id)
        except (OSError, ValueError):
            LOGGER.info("Connection ended: %s", client_id)
        finally:
            if session:
                sessions.unregister(session["user_id"], client_id)

            session.clear()
            registry.unregister(client_id)
            LOGGER.info("Disconnected %s; active=%d",
                        client_id, registry.count())


def run_server(host: str = HOST, port: int = PORT) -> None:
    """Start the TLS server and manage concurrent connections.

    Create a worker thread for each accepted client and close
    active connections when the server is interrupted.

    Args:
        host: IPv4 address on which the server listens.
        port: TCP listening port.

    Raises:
        OSError: If a server socket operation fails.
        OverflowError: If the port is outside the valid range.
    """
    registry = ClientRegistry()
    sessions = SessionRegistry()
    limiter = LoginLimiter()
    database = Database()
    auth = AuthService(database)
    contacts = ContactService(database, sessions)
    tls_context = create_server_context()
    workers: list[threading.Thread] = []

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind((host, port))
        listener.listen()
        LOGGER.info("Listening on %s:%d", host, port)

        try:
            while True:
                connection, address = listener.accept()
                workers = [worker for worker in workers
                           if worker.is_alive()]

                worker = threading.Thread(
                    target=handle_client,
                    args=(
                        connection, address, registry,
                        auth, tls_context, sessions, limiter, contacts,
                    ),
                    daemon=True,
                )
                worker.start()
                workers.append(worker)

        except KeyboardInterrupt:
            LOGGER.info("Stopping server.")
        finally:
            for connection in registry.connections():
                try:
                    connection.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

            for worker in workers:
                worker.join(timeout=1)


def main() -> None:
    """Configure logging and start the TCP server."""
    parser = argparse.ArgumentParser(description="Port2K server")
    parser.add_argument("--port", type=int, default=PORT,
                        help="TCP listening port.")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO,
                        format="[%(levelname)s] %(message)s")

    run_server(port=args.port)


if __name__ == "__main__":
    main()
