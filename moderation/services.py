from courses.models import Course, Lesson
from feed.models import Comment, Post

from .models import Report

VALID_CONTENT_TYPES = {"post", "comment", "course", "lesson"}


def get_target(content_type, content_id):
    """Return the target object for a report, or None if missing/invalid."""
    if content_type == "post":
        return Post.objects.filter(pk=content_id).first()
    if content_type == "comment":
        return Comment.objects.select_related("post").filter(pk=content_id).first()
    if content_type == "course":
        return Course.objects.filter(pk=content_id).first()
    if content_type == "lesson":
        return Lesson.objects.select_related("course").filter(pk=content_id).first()
    return None


def target_detail_url(target, content_type):
    """Return the canonical detail URL for a report target, or None."""
    if target is None:
        return None
    if content_type == "post":
        return f"/feed/{target.pk}/"
    if content_type == "comment":
        return f"/feed/{target.post_id}/#comment-{target.pk}"
    if content_type == "course":
        return target.get_absolute_url()
    if content_type == "lesson":
        return f"/courses/{target.course.slug}/lessons/{target.pk}/"
    return None


def target_preview(target, content_type, limit=200):
    """Short plain-text preview shown in report forms/queue."""
    if target is None:
        return ""
    if content_type == "post":
        text = target.body
    elif content_type == "comment":
        text = target.body
    elif content_type == "course":
        text = f"{target.title} — {target.description}"
    elif content_type == "lesson":
        text = f"{target.title} — {target.body}"
    else:
        text = str(target)
    text = " ".join(str(text).split())
    if len(text) > limit:
        return text[: limit - 1].rstrip() + "…"
    return text


def hide_target(content_type, content_id):
    target = get_target(content_type, content_id)
    if target is None:
        return None
    if not target.is_hidden:
        target.is_hidden = True
        target.save(update_fields=["is_hidden"])
    return target


def delete_target(content_type, content_id):
    target = get_target(content_type, content_id)
    if target is None:
        return False
    target.delete()
    return True


def can_report(user, content_type, content_id):
    if not user.is_authenticated:
        return False
    return not Report.objects.filter(
        reporter=user,
        content_type=content_type,
        content_id=content_id,
        status=Report.STATUS_PENDING,
    ).exists()


def can_moderate(user):
    return bool(user.is_authenticated and (user.is_staff or user.is_superuser))
