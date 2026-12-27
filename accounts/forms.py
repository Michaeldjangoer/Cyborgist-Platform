"""Forms for sign-up, login, and profile editing."""
from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm, UsernameField

User = get_user_model()


class SignUpForm(UserCreationForm):
    """Create a Cyborgist account with a public username and private email.

    The username is required: it is the user's public handle and the
    ``USERNAME_FIELD`` on the custom user model. Email is also required and
    kept private; it can be used to log in.
    """

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("email", "username", "password1", "password2")

    field_order = ["email", "username", "password1", "password2"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # The base form focuses the username; email comes first on this form.
        self.fields["username"].widget.attrs.pop("autofocus", None)
        self.fields["email"].widget.attrs.update(
            {
                "autofocus": True,
                "autocomplete": "email",
                "placeholder": "you@example.com",
            }
        )
        self.fields["username"].widget.attrs.update(
            {
                "autocomplete": "username",
                "placeholder": "Choose a public username",
            }
        )
        self.fields["email"].label = "Email"
        self.fields["email"].help_text = "Kept private. You can use it to log in."
        self.fields["username"].help_text = (
            "Your public handle and profile URL. It may not contain the @ character."
        )

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account with this email already exists.")
        return email

    def clean_username(self):
        username = super().clean_username()
        if username and "@" in username:
            raise forms.ValidationError("Username may not contain the '@' character.")
        return username


class EmailOrUsernameAuthenticationForm(AuthenticationForm):
    """Log in with either an email address or a username, plus password."""

    username = forms.CharField(
        label="Email or username",
        max_length=254,
        widget=forms.TextInput(
            attrs={
                "autofocus": True,
                "autocomplete": "username",
                "placeholder": "you@example.com or your username",
            }
        ),
    )

    error_messages = {
        "invalid_login": (
            "Please enter a correct email or username and password. "
            "Note that both fields may be case-sensitive."
        ),
        "inactive": "This account is inactive.",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # AuthenticationForm limits this field to the USERNAME_FIELD length
        # (150), but email addresses can be up to 254 characters long.
        self.fields["username"].max_length = 254
        self.fields["username"].widget.attrs["maxlength"] = 254

    @staticmethod
    def _resolve_username(identifier: str) -> str:
        """Map an email address to its username so ModelBackend can log in."""
        user = User.objects.filter(username__iexact=identifier).first()
        if user is not None:
            return user.username
        user = User.objects.filter(email__iexact=identifier).first()
        if user is not None:
            return user.username
        return identifier

    def clean(self):
        identifier = self.cleaned_data.get("username")
        if identifier:
            # AuthenticationForm.clean() authenticates with username=...,
            # so swap an email address for the matching username first.
            self.cleaned_data["username"] = self._resolve_username(identifier)
        return super().clean()


class ProfileEditForm(forms.Form):
    """Edit the two fields a member may change in Phase C1."""

    username = UsernameField(
        label="Username",
        max_length=150,
        help_text="Your public handle. It appears in your profile URL.",
        widget=forms.TextInput(attrs={"autocomplete": "username"}),
    )
    bio = forms.CharField(
        label="Bio",
        required=False,
        max_length=500,
        help_text=(
            "Up to 500 characters. Keep it within Cyborgist's content rules: "
            "no adult content."
        ),
        widget=forms.Textarea(attrs={"rows": 5}),
    )

    def __init__(self, *args, user, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if "@" in username:
            raise forms.ValidationError("Username may not contain the '@' character.")
        taken = User.objects.filter(username__iexact=username).exclude(pk=self.user.pk)
        if taken.exists():
            raise forms.ValidationError("This username is already taken.")
        return username

    def save(self):
        user = self.user
        user.username = self.cleaned_data["username"]
        user.save(update_fields=["username"])

        profile = user.profile
        profile.bio = self.cleaned_data["bio"]
        profile.save()
        return user
