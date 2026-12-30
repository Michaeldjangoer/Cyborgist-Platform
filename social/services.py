"""Helper functions for reading and changing follow relationships.

All follow logic lives in the ``social`` app; ``accounts.User`` is left
untouched so the accounts app does not need to know about follows.
"""
from .models import Follow


class SelfFollowError(ValueError):
    """Raised when a member tries to follow themselves."""


def is_following(follower, following):
    """Return True when ``follower`` currently follows ``following``."""
    if (
        follower is None
        or following is None
        or not getattr(follower, "is_authenticated", False)
        or not getattr(following, "is_authenticated", False)
        or follower.pk == following.pk
    ):
        return False
    return Follow.objects.filter(follower=follower, following=following).exists()


def follow(follower, following):
    """Create a follow row if it does not exist yet and return it.

    Following the same member twice is a no-op. Self-follow is rejected.
    """
    if follower.pk == following.pk:
        raise SelfFollowError("You cannot follow yourself.")
    follow_row, created = Follow.objects.get_or_create(
        follower=follower,
        following=following,
    )
    if created:
        from notifications.services import notify

        notify(
            recipient=following,
            actor=follower,
            verb="follow",
            target_url=f"/accounts/u/{follower.username}/",
            message=f"{follower.username} followed you",
        )
    return follow_row


def unfollow(follower, following):
    """Delete the follow row if it exists. Returns how many rows were removed."""
    deleted, _details = Follow.objects.filter(
        follower=follower,
        following=following,
    ).delete()
    return deleted


def toggle_follow(follower, following):
    """Follow or unfollow and return the new state (True = now following)."""
    if is_following(follower, following):
        unfollow(follower, following)
        return False
    follow(follower, following)
    return True


def followers_count(user):
    """Number of members who follow ``user``."""
    return Follow.objects.filter(following=user).count()


def following_count(user):
    """Number of members ``user`` follows."""
    return Follow.objects.filter(follower=user).count()
