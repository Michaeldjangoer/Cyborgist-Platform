"""Shared constants and light-weight content guardrails for the feed."""
import re

# The only topics allowed on Cyborgist, plus a neutral fallback.
POST_CATEGORIES = [
    ("art", "Art"),
    ("science", "Science"),
    ("technology", "Technology"),
    ("sports", "Sports"),
    ("philosophy", "Philosophy"),
    ("personal_development", "Personal Development"),
    ("general", "General"),
]

# A small, dependency-free list of terms that point to adult/sexual/nude
# content, which is forbidden on Cyborgist. This is a soft guardrail, not a
# full moderation system; images are reviewed separately.
FORBIDDEN_CONTENT_TERMS = (
    "porn",
    "pornography",
    "pornographic",
    "porno",
    "xxx",
    "nsfw",
    "nude",
    "nudes",
    "nudity",
    "naked",
    "sexual",
    "sexually",
    "sex",
    "erotic",
    "erotica",
    "onlyfans",
    "adult content",
    "explicit content",
)

# Match whole words/phrases (so "Sussex" is not flagged for "sex") and allow
# arbitrary whitespace inside multi-word phrases such as "adult content".
_FORBIDDEN_CONTENT_RE = re.compile(
    r"(?<!\w)(?:"
    + "|".join(
        r"\s+".join(re.escape(part) for part in term.split())
        for term in FORBIDDEN_CONTENT_TERMS
    )
    + r")(?!\w)",
    re.IGNORECASE,
)

FORBIDDEN_CONTENT_ERROR = "This content is not allowed on Cyborgist."


def contains_forbidden_content(text: str) -> bool:
    """Return True when *text* contains a banned adult/sexual/nude term."""
    return bool(text and _FORBIDDEN_CONTENT_RE.search(text))
