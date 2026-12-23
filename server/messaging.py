"""Validate and route encrypted messages between accounts."""

from server.client_registry import ClientRegistry
from server.contacts import ContactService
from server.session_registry import SessionRegistry
from shared.encrypted_message import validate_encrypted_message


class MessagingError(ValueError):
    """Represent a rejected messaging operation."""


def route_message(
    sender_id: str,
    message: dict[str, object],
    contacts: ContactService,
    sessions: SessionRegistry,
    registry: ClientRegistry,
) -> dict[str, str]:
    """Route an encrypted message to an online or offline contact."""
    try:
        record = validate_encrypted_message(message)
    except ValueError as error:
        raise MessagingError(str(error)) from error

    if record["sender_id"] != sender_id:
        raise MessagingError("Unexpected message sender.")

    recipient_id = record["recipient_id"]

    if not contacts.can_message(sender_id, recipient_id):
        raise MessagingError("Contact unavailable.")

    if not contacts.queue_pending_message(record):
        raise MessagingError("Unable to queue message.")

    recipient = sessions.get(recipient_id)

    if recipient is not None:
        registry.queue_event(
            recipient["client_id"],
            "message_received",
            record,
        )

    return record
