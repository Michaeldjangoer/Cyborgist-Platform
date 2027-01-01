from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils.text import slugify

from .constants import COURSE_CATEGORIES


class Course(models.Model):
    """A community-created course with ordered lessons."""

    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    description = models.TextField()
    cover_image = models.ImageField(
        upload_to="courses/%Y/%m/",
        blank=True,
        null=True,
    )
    category = models.CharField(
        max_length=32,
        choices=COURSE_CATEGORIES,
        default="general",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="courses_created",
    )
    is_published = models.BooleanField(default=False)
    is_hidden = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title

    def _generate_unique_slug(self):
        """Build a unique slug from the title, appending -2, -3, ... if needed."""
        max_length = self._meta.get_field("slug").max_length
        base = slugify(self.title)[:max_length] or "course"
        candidate = base
        suffix = 2
        existing = Course.objects.all()
        if self.pk:
            existing = existing.exclude(pk=self.pk)
        while existing.filter(slug=candidate).exists():
            suffix_text = f"-{suffix}"
            candidate = f"{base[: max_length - len(suffix_text)]}{suffix_text}"
            suffix += 1
        return candidate

    def save(self, *args, **kwargs):
        # Fill the slug only on first save. Once set, it never changes, even
        # when the title is edited later, so course URLs stay stable.
        if not self.slug:
            self.slug = self._generate_unique_slug()
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("courses:detail", kwargs={"slug": self.slug})


class Lesson(models.Model):
    """One ordered lesson inside a course."""

    course = models.ForeignKey(
        Course,
        on_delete=models.CASCADE,
        related_name="lessons",
    )
    title = models.CharField(max_length=200)
    body = models.TextField()
    order = models.PositiveIntegerField(default=0, db_index=True)
    video_url = models.URLField(blank=True)
    is_hidden = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["course", "order", "id"]

    def __str__(self):
        return f"{self.course.title} — {self.title}"
