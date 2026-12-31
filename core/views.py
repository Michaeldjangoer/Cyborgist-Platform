"""Public pages owned by the core app: landing, rules, and sub-brand placeholders."""
from django.shortcuts import render

# The only content topics allowed on Cyborgist.
TOPICS = [
    {
        "name": "Art",
        "description": "Visual art, design, and creative work.",
    },
    {
        "name": "Science",
        "description": "Research, discoveries, and scientific ideas.",
    },
    {
        "name": "Technology",
        "description": "Software, engineering, and emerging tools.",
    },
    {
        "name": "Sports",
        "description": "Training, performance, and sports discussion.",
    },
    {
        "name": "Philosophy",
        "description": "Ideas, ethics, and critical thinking.",
    },
    {
        "name": "Personal Development",
        "description": "Habits, learning, and self-improvement.",
    },
]

# Sub-brands are placeholders for now. Their codebases stay separate from Cyborgist.
SUB_BRANDS = {
    "carender": {"name": "Carender"},
    "caromputer": {"name": "Caromputer"},
}


def home(request):
    """Landing page: what Cyborgist is, allowed topics, and sub-brand links."""
    return render(request, "core/landing.html", {"topics": TOPICS})


def about(request):
    """About and community rules, including the ban on adult content."""
    return render(request, "core/about.html", {"topics": TOPICS})


def support(request):
    """Static support page with future tier placeholders; no payments yet."""
    return render(request, "core/support.html")


def subbrand(request, slug):
    """Simple placeholder page for a Cyborgist sub-brand."""
    brand = SUB_BRANDS[slug]
    return render(request, "core/subbrand.html", {"brand": brand})
