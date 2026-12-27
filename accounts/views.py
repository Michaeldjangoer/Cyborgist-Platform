"""Authentication and profile views built on Django's auth framework."""
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import LoginView
from django.shortcuts import redirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, DetailView, FormView, TemplateView

from .forms import EmailOrUsernameAuthenticationForm, ProfileEditForm, SignUpForm
from .models import User


class SignUpView(CreateView):
    """Register a new account, log the member in, and open their profile."""

    form_class = SignUpForm
    template_name = "accounts/signup.html"
    success_url = reverse_lazy("accounts:profile")

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect("accounts:profile")
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        response = super().form_valid(form)
        login(self.request, self.object)
        messages.success(self.request, "Your account has been created.")
        return response


class UserLoginView(LoginView):
    """Log in with email or username using Django's built-in LoginView."""

    template_name = "accounts/login.html"
    authentication_form = EmailOrUsernameAuthenticationForm
    redirect_authenticated_user = True


class ProfileView(LoginRequiredMixin, TemplateView):
    """The signed-in member's own profile, including private details."""

    template_name = "accounts/profile.html"


class PublicProfileView(DetailView):
    """Public profile page. It never includes private account data."""

    model = User
    template_name = "accounts/profile_public.html"
    context_object_name = "profile_user"
    slug_field = "username"
    slug_url_kwarg = "username"
    queryset = User.objects.select_related("profile")


class ProfileEditView(LoginRequiredMixin, FormView):
    """Minimal profile editing: username and bio."""

    template_name = "accounts/profile_edit.html"
    form_class = ProfileEditForm
    success_url = reverse_lazy("accounts:profile")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["user"] = self.request.user
        return kwargs

    def get_initial(self):
        return {
            "username": self.request.user.username,
            "bio": self.request.user.profile.bio,
        }

    def form_valid(self, form):
        form.save()
        messages.success(self.request, "Your profile has been updated.")
        return super().form_valid(form)
