"""Constants for the courses app.

Cyborgist has one shared list of allowed topics, so courses reuse the feed's
category choices instead of duplicating them.
"""
from feed.constants import (
    FORBIDDEN_CONTENT_ERROR,
    POST_CATEGORIES,
    contains_forbidden_content,
)

COURSE_CATEGORIES = POST_CATEGORIES

__all__ = [
    "COURSE_CATEGORIES",
    "FORBIDDEN_CONTENT_ERROR",
    "contains_forbidden_content",
]
