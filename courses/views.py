"""Placeholder view for the courses module (built in Phase C3)."""
from django.shortcuts import render

PLACEHOLDER = {
    "name": "Courses",
    "phase": "Phase C3",
    "lead": (
        "Courses are not open yet. Phase C3 adds the course model plus list and "
        "detail pages, with no real payment system yet."
    ),
}


def placeholder(request):
    return render(request, "courses/placeholder.html", {"module": PLACEHOLDER})
