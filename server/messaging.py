"""Validate and route real-time messages between accounts."""

from datetime import datetime, timezone
from uuid import uuid4

from server.client_registry import ClientRegistry
from server.contacts import ContactService
from server.session_registry import SessionRegistry
from shared.message_validation import (
    validate_content,
    validate_identifier,
)


class MessagingError(ValueError):
    """Represent a rejected messaging operation."""


def route_message(
    sender_id: str,
    recipient_id: str,
    content: str,
    contacts: ContactService,
    sessions: SessionRegistry,
    registry: ClientRegistry,
) -> dict[str, str]:
    """Route a text message to an online or offline recipient.

    Args:
        sender_id: Authenticated sender account identifier.
        recipient_id: Permanent recipient account identifier.
        content: Text message content.
        contacts: Shared contact management service.
        sessions: Shared authenticated session registry.
        registry: Shared client connection registry.

    Returns:
        Message metadata and content accepted for transmission.

    Raises:
        MessagingError: If the message cannot be accepted.
    """
    try:
        validate_identifier(sender_id, "sender ID")
        validate_identifier(recipient_id, "recipient ID")
        validate_content(content)
    except ValueError as error:
        raise MessagingError(str(error)) from error

    if sender_id == recipient_id:
        raise MessagingError("You cannot message yourself.")

    if not contacts.can_message(sender_id, recipient_id):
        raise MessagingError("Contact unavailable.")

    message = {
        "message_id": str(uuid4()),
        "sender_id": sender_id,
        "recipient_id": recipient_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "content": content,
    }

    if not contacts.queue_pending_message(message):
        raise MessagingError("Unable to queue message.")

    recipient = sessions.get(recipient_id)

    if recipient is not None:
        registry.queue_event(
            recipient["client_id"], "message_received", message,
        )

    return message
