from django.conf import settings
from django.db import models

from .constants import POST_CATEGORIES


class Post(models.Model):
    """A short community post with an optional image."""

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="posts",
    )
    body = models.TextField()
    category = models.CharField(
        max_length=32,
        choices=POST_CATEGORIES,
        default="general",
    )
    image = models.ImageField(
        upload_to="posts/%Y/%m/",
        blank=True,
        null=True,
    )
    is_hidden = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.body[:40]} — {self.author.username}"

    @property
    def like_count(self):
        """Number of likes.

        Views annotate ``like_count`` so lists do not issue a query per post;
        the fallback keeps direct model instances convenient to use.
        """
        if hasattr(self, "_like_count"):
            return self._like_count
        return self.likes.count()

    @like_count.setter
    def like_count(self, value):
        # QuerySet.annotate(like_count=...) assigns through setattr().
        self._like_count = value

    @property
    def comment_count(self):
        """Number of comments.

        List and detail views annotate ``comment_count`` to avoid a query per
        post; the fallback keeps direct model instances convenient to use.
        """
        if hasattr(self, "_comment_count"):
            return self._comment_count
        return self.comments.count()

    @comment_count.setter
    def comment_count(self, value):
        self._comment_count = value


class Comment(models.Model):
    """A comment on a post, shown oldest first in conversation order."""

    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name="comments",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="comments",
    )
    parent = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="replies",
    )
    body = models.TextField()
    is_hidden = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self):
        return f"{self.body[:40]} - {self.author.username}"

    @property
    def like_count(self):
        """Number of likes.

        Detail views annotate ``like_count`` so each comment does not issue a
        query; the fallback keeps direct model instances convenient to use.
        """
        if hasattr(self, "_like_count"):
            return self._like_count
        return self.likes.count()

    @like_count.setter
    def like_count(self, value):
        # QuerySet.annotate(like_count=...) assigns through setattr().
        self._like_count = value


class Like(models.Model):
    """One like per user per post."""

    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name="likes",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="post_likes",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["post", "user"],
                name="unique_like_per_user_post",
            )
        ]

    def __str__(self):
        return f"{self.user.username} likes post {self.post_id}"


class CommentLike(models.Model):
    """One like per user per comment."""

    comment = models.ForeignKey(
        Comment,
        on_delete=models.CASCADE,
        related_name="likes",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="comment_likes",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["comment", "user"],
                name="unique_comment_like_per_user",
            )
        ]

    def __str__(self):
        return f"{self.user.username} likes comment {self.comment_id}"
