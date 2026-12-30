"""In-app notifications for follows, likes, and comments."""
from django.conf import settings
from django.db import models


class Notification(models.Model):
    """One activity notification for a member."""

    VERB_FOLLOW = "follow"
    VERB_LIKE = "like"
    VERB_COMMENT = "comment"
    VERB_CHOICES = [
        (VERB_FOLLOW, "Follow"),
        (VERB_LIKE, "Like"),
        (VERB_COMMENT, "Comment"),
    ]

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="acted_notifications",
    )
    verb = models.CharField(max_length=20, choices=VERB_CHOICES)
    target_url = models.CharField(max_length=500)
    message = models.CharField(max_length=300)
    is_read = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.actor.username} {self.verb} -> {self.recipient.username}"
