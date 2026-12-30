"""Small helpers for creating and reading in-app notifications."""
from .models import Notification


def notify(recipient, actor, verb, target_url, message):
    """Create a notification unless the member is acting on themselves.

    Returns the new ``Notification`` or ``None`` when skipped. Duplicate
    unread notifications are intentionally allowed in this phase.
    """
    if recipient == actor or recipient.pk == actor.pk:
        return None
    return Notification.objects.create(
        recipient=recipient,
        actor=actor,
        verb=verb,
        target_url=target_url,
        message=message,
    )


def unread_count(user):
    """Return how many unread notifications ``user`` has."""
    if user is None or not getattr(user, "is_authenticated", False):
        return 0
    return Notification.objects.filter(recipient=user, is_read=False).count()


def mark_read(notification):
    """Mark one notification as read and return it."""
    if not notification.is_read:
        notification.is_read = True
        notification.save(update_fields=["is_read"])
    return notification


def mark_all_read(user):
    """Mark every unread notification for ``user`` as read."""
    if user is None or not getattr(user, "is_authenticated", False):
        return 0
    return Notification.objects.filter(recipient=user, is_read=False).update(
        is_read=True
    )
