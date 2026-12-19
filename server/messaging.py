"""Validate and route real-time messages between accounts."""

from datetime import datetime, timezone
from uuid import UUID, uuid4

from server.client_registry import ClientRegistry
from server.contacts import ContactService
from server.session_registry import SessionRegistry

MAX_TEXT_LENGTH = 4000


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
    """Route a text message to an authenticated recipient.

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
        MessagingError: If the message cannot be routed.
    """
    try:
        if str(UUID(recipient_id)) != recipient_id:
            raise ValueError("Invalid UUID.")
    except ValueError as error:
        raise MessagingError("Invalid recipient ID.") from error

    if sender_id == recipient_id:
        raise MessagingError("You cannot message yourself.")

    if not content.strip():
        raise MessagingError("Message cannot be empty.")

    if len(content) > MAX_TEXT_LENGTH:
        raise MessagingError("Message is too long.")

    if not contacts.can_message(sender_id, recipient_id):
        raise MessagingError("Contact unavailable.")

    recipient = sessions.get(recipient_id)

    if recipient is None or recipient["status"] == "Invisible":
        raise MessagingError("Recipient unavailable.")

    message = {
        "message_id": str(uuid4()),
        "sender_id": sender_id,
        "recipient_id": recipient_id,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "content": content,
    }

    queued = registry.queue_event(
        recipient["client_id"], "message_received", message,
    )

    if not queued:
        raise MessagingError("Unable to queue message.")

    return message
