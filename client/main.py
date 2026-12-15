"""Provide a temporary command-line interface for Port2K."""

import argparse

from client.network import MessengerClient


def main() -> None:
    """Parse arguments, configure logging and start the server."""
    parser = argparse.ArgumentParser(description="Port2K client")
    parser.add_argument("--port", type=int, default=5050,
                        help="Server TCP port.")

    args = parser.parse_args()
    client = MessengerClient()

    try:
        client_id = client.connect(port=args.port)
        print(f"Connected. Client ID: {client_id}")
        print("Commands: ping, exit")

        while True:
            command = input("> ").strip().lower()

            if command == "exit":
                break
            if command == "ping":
                print("Pong!" if client.ping() else "Unexpected response.")
            else:
                print("Unknown command. Use ping or exit.")

    except (OSError, ValueError) as error:
        print(f"Connection error: {error}")
    except (KeyboardInterrupt, EOFError):
        pass
    finally:
        client.disconnect()
        print("Disconnected.")


if __name__ == "__main__":
    main()
