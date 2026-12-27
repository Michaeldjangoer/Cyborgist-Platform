"""Forms for creating and editing courses and lessons."""
from django import forms

from .constants import (
    COURSE_CATEGORIES,
    FORBIDDEN_CONTENT_ERROR,
    contains_forbidden_content,
)
from .models import Course, Lesson

MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024
IMAGE_TOO_LARGE_ERROR = "Images must be 5 MB or smaller."


class ContentGuardrailMixin:
    """Small shared helper for form-level banned-content checks."""

    @staticmethod
    def check_forbidden_content(value):
        if contains_forbidden_content(value):
            raise forms.ValidationError(FORBIDDEN_CONTENT_ERROR)
        return value


class CourseForm(ContentGuardrailMixin, forms.ModelForm):
    title = forms.CharField(
        max_length=200,
        label="Title",
        widget=forms.TextInput(attrs={"placeholder": "Course title"}),
        help_text="Up to 200 characters.",
    )
    description = forms.CharField(
        label="Description",
        max_length=3000,
        widget=forms.Textarea(
            attrs={
                "rows": 8,
                "maxlength": 3000,
                "placeholder": "What will members learn in this course?",
            }
        ),
        help_text="Up to 3000 characters.",
    )
    category = forms.ChoiceField(
        label="Category",
        choices=COURSE_CATEGORIES,
        required=False,
        initial="general",
        help_text="Choose one of the Cyborgist topics.",
    )
    cover_image = forms.ImageField(
        label="Cover image (optional)",
        required=False,
        widget=forms.ClearableFileInput(attrs={"accept": "image/*"}),
        help_text=(
            "Optional, up to 5 MB. Adult/sexual/nude imagery is forbidden "
            "and will be removed. Images are not scanned automatically."
        ),
    )
    is_published = forms.BooleanField(
        label="Publish this course",
        required=False,
        help_text=(
            "Published courses are visible to everyone. Unpublished courses "
            "are visible only to you and site admins."
        ),
    )

    class Meta:
        model = Course
        fields = ("title", "description", "category", "cover_image", "is_published")

    def clean_title(self):
        return self.check_forbidden_content(self.cleaned_data["title"].strip())

    def clean_description(self):
        return self.check_forbidden_content(self.cleaned_data["description"].strip())

    def clean_category(self):
        return self.cleaned_data.get("category") or "general"

    def clean_cover_image(self):
        image = self.cleaned_data.get("cover_image")
        if image and image.size > MAX_IMAGE_SIZE_BYTES:
            raise forms.ValidationError(IMAGE_TOO_LARGE_ERROR)
        return image


class LessonForm(ContentGuardrailMixin, forms.ModelForm):
    title = forms.CharField(
        max_length=200,
        label="Title",
        widget=forms.TextInput(attrs={"placeholder": "Lesson title"}),
        help_text="Up to 200 characters.",
    )
    body = forms.CharField(
        label="Lesson body",
        max_length=5000,
        widget=forms.Textarea(
            attrs={
                "rows": 12,
                "maxlength": 5000,
                "placeholder": "Write the lesson content.",
            }
        ),
        help_text="Up to 5000 characters.",
    )
    order = forms.IntegerField(
        label="Order",
        min_value=0,
        required=False,
        initial=0,
        help_text="Lessons are shown in ascending order. Use 0 for the first lesson.",
    )
    video_url = forms.URLField(
        label="Video URL (optional)",
        required=False,
        widget=forms.URLInput(
            attrs={"placeholder": "https://www.youtube.com/watch?v=..."}
        ),
        help_text=(
            "Optional. YouTube and Vimeo links are embedded on the lesson "
            "page; other links are shown as plain links."
        ),
    )

    class Meta:
        model = Lesson
        fields = ("title", "body", "order", "video_url")

    def clean_title(self):
        return self.check_forbidden_content(self.cleaned_data["title"].strip())

    def clean_body(self):
        return self.check_forbidden_content(self.cleaned_data["body"].strip())

    def clean_order(self):
        order = self.cleaned_data.get("order")
        return 0 if order is None else order
