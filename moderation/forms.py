from django import forms

from .models import Report


class ReportForm(forms.ModelForm):
    class Meta:
        model = Report
        fields = ["reason"]
        widgets = {
            "reason": forms.Textarea(
                attrs={
                    "rows": 4,
                    "maxlength": "500",
                    "placeholder": "Describe why this content should be reviewed.",
                }
            )
        }
        labels = {"reason": "Reason"}
        help_texts = {"reason": "Up to 500 characters."}

    def clean_reason(self):
        reason = (self.cleaned_data.get("reason") or "").strip()
        if not reason:
            raise forms.ValidationError("Please provide a reason for the report.")
        if len(reason) > 500:
            raise forms.ValidationError("Reason must be 500 characters or fewer.")
        return reason
