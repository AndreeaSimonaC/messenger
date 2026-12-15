"""Run a multi-client TCP server using one thread per connection."""

import argparse
import logging
import socket
import threading

from server.client_registry import ClientRegistry
from shared.protocol import receive_message, send_message

HOST = "127.0.0.1"
PORT = 5050
LOGGER = logging.getLogger(__name__)


def handle_client(connection: socket.socket, address: tuple[str, int],
                  registry: ClientRegistry) -> None:
    """Manage a client connection and process control requests.

    Register the client, send its ID, process requests and remove
    the connection from the registry when it terminates.

    Args:
        connection: Connected TCP socket.
        address: Client IPv4 address and source port.
        registry: Shared registry of active client connections.
    """
    with connection:
        client_id = registry.register(connection)

        try:
            LOGGER.info("Connected %s from %s; active=%d",
                        client_id, address, registry.count())

            send_message(connection, {
                "type": "welcome",
                "client_id": client_id,
            })

            while True:
                message = receive_message(connection)
                message_type = message.get("type")

                if message_type == "disconnect":
                    break
                if message_type == "ping":
                    send_message(connection, {"type": "pong"})
                else:
                    send_message(connection, {
                        "type": "error",
                        "message": "Unsupported request.",
                    })

        except (OSError, ValueError) as error:
            LOGGER.info("Connection ended: %s (%s)", client_id, error)
        finally:
            registry.unregister(client_id)
            LOGGER.info("Disconnected %s; active=%d",
                        client_id, registry.count())


def run_server(host: str = HOST, port: int = PORT) -> None:
    """Start the TCP server and manage concurrent connections.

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
                    args=(connection, address, registry),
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
