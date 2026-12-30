"""Query parsing and validation for the public search page."""
from django import forms

SEARCH_TYPE_CHOICES = (
    ("all", "All"),
    ("posts", "Posts"),
    ("courses", "Courses"),
    ("users", "Users"),
)
SEARCH_TYPE_VALUES = {value for value, _label in SEARCH_TYPE_CHOICES}
MAX_QUERY_LENGTH = 100


def normalize_search_type(value):
    """Return a valid type value, treating anything else as ``all``."""
    if value in SEARCH_TYPE_VALUES:
        return value
    return "all"


class SearchForm(forms.Form):
    """Parse ``q`` and ``type`` from GET parameters."""

    q = forms.CharField(
        label="Search",
        required=False,
        max_length=MAX_QUERY_LENGTH,
        widget=forms.SearchInput(
            attrs={
                "class": "search-input",
                "placeholder": "Search posts, courses, and people",
                "maxlength": MAX_QUERY_LENGTH,
                "autocomplete": "off",
            }
        ),
        error_messages={
            "max_length": (
                f"Search query must be {MAX_QUERY_LENGTH} characters or fewer."
            ),
        },
    )
    type = forms.CharField(required=False, widget=forms.HiddenInput)

    def clean_q(self):
        return (self.cleaned_data.get("q") or "").strip()

    def clean_type(self):
        return normalize_search_type(self.cleaned_data.get("type"))
