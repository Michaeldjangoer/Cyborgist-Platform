"""Placeholder view for the feed module (built in Phase C2)."""
from django.shortcuts import render

PLACEHOLDER = {
    "name": "Feed",
    "phase": "Phase C2",
    "lead": (
        "The Cyborgist feed is not open yet. It arrives in Phase C2 with short "
        "text and image posts and a basic like system."
    ),
}


def placeholder(request):
    return render(request, "feed/placeholder.html", {"module": PLACEHOLDER})
