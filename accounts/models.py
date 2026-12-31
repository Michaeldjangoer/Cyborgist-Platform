"""Accounts models: a custom user and a profile ready for Phase C1."""
from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Project user model.

    Defined now, before the first migration, so later phases can extend it
    without swapping the user table.
    """

    email = models.EmailField("email address", unique=True)
    is_instructor = models.BooleanField(default=False)

    def save(self, *args, **kwargs):
        """Keep superusers in the instructor role automatically."""
        if self.is_superuser and not self.is_instructor:
            self.is_instructor = True
            update_fields = kwargs.get("update_fields")
            if update_fields is not None:
                kwargs["update_fields"] = set(update_fields) | {
                    "is_instructor"
                }
        super().save(*args, **kwargs)


class Profile(models.Model):
    """Public profile details kept separate from authentication data."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile",
    )
    display_name = models.CharField(max_length=80, blank=True)
    bio = models.TextField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:
        return self.display_name or self.user.get_username()
