"""Forms for creating feed posts."""
from django import forms

from .constants import (
    FORBIDDEN_CONTENT_ERROR,
    POST_CATEGORIES,
    contains_forbidden_content,
)
from .models import Comment, Post

MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024
IMAGE_TOO_LARGE_ERROR = "Images must be 5 MB or smaller."


class PostForm(forms.ModelForm):
    """Create a post with a length-limited body and topic guardrails."""

    category = forms.ChoiceField(
        label="Category",
        choices=POST_CATEGORIES,
        required=False,
        initial="general",
        help_text="Choose one of the Cyborgist topics.",
    )
    body = forms.CharField(
        label="Post",
        max_length=1000,
        widget=forms.Textarea(
            attrs={
                "rows": 6,
                "maxlength": 1000,
                "placeholder": "Share an idea from one of the allowed topics.",
            }
        ),
        help_text="Up to 1000 characters.",
    )
    image = forms.ImageField(
        label="Image (optional)",
        required=False,
        help_text=(
            "Optional, up to 5 MB. Adult/sexual/nude imagery is forbidden "
            "and will be removed. Images are not scanned automatically."
        ),
        widget=forms.ClearableFileInput(attrs={"accept": "image/*"}),
    )

    class Meta:
        model = Post
        fields = ("body", "category", "image")

    def clean_category(self):
        # An omitted/blank category falls back to the model default.
        return self.cleaned_data.get("category") or "general"

    def clean_body(self):
        body = self.cleaned_data["body"].strip()
        if not body:
            raise forms.ValidationError("Write something before posting.")
        if contains_forbidden_content(body):
            raise forms.ValidationError(FORBIDDEN_CONTENT_ERROR)
        return body

    def clean_image(self):
        image = self.cleaned_data.get("image")
        if image and image.size > MAX_IMAGE_SIZE_BYTES:
            raise forms.ValidationError(IMAGE_TOO_LARGE_ERROR)
        return image


class CommentForm(forms.ModelForm):
    """Create or edit a comment with the same content guardrails as posts."""

    body = forms.CharField(
        label="Comment",
        max_length=1000,
        widget=forms.Textarea(
            attrs={
                "rows": 3,
                "maxlength": 1000,
                "placeholder": "Add to the conversation.",
            }
        ),
        help_text="Up to 1000 characters. No adult, sexual, or nude content.",
    )

    class Meta:
        model = Comment
        fields = ("body",)

    def clean_body(self):
        body = self.cleaned_data["body"].strip()
        if not body:
            raise forms.ValidationError("Write a comment before posting.")
        if contains_forbidden_content(body):
            raise forms.ValidationError(FORBIDDEN_CONTENT_ERROR)
        return body
