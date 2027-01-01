from django.conf import settings
from django.db import models
from django.db.models import Q


class Report(models.Model):
    """A user report against a content item, reviewed by staff."""

    CONTENT_TYPE_CHOICES = [
        ("post", "Post"),
        ("comment", "Comment"),
        ("course", "Course"),
        ("lesson", "Lesson"),
    ]
    STATUS_PENDING = "pending"
    STATUS_RESOLVED = "resolved"
    STATUS_DISMISSED = "dismissed"
    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_RESOLVED, "Resolved"),
        (STATUS_DISMISSED, "Dismissed"),
    ]

    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="reports_made",
    )
    content_type = models.CharField(max_length=20, choices=CONTENT_TYPE_CHOICES)
    content_id = models.PositiveIntegerField()
    reason = models.CharField(max_length=500)
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_PENDING,
        db_index=True,
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reports_resolved",
    )
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["reporter", "content_type", "content_id"],
                condition=Q(status="pending"),
                name="unique_pending_report_per_user_content",
            )
        ]

    def __str__(self):
        return (
            f"{self.reporter.username} reported {self.content_type} "
            f"#{self.content_id} ({self.status})"
        )
