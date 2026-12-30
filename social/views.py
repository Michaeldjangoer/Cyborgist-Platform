"""Views for the follow system: follow toggle and follower/following lists."""
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views import View
from django.views.generic import ListView

from .models import Follow
from .services import toggle_follow

User = get_user_model()


class FollowToggleView(LoginRequiredMixin, View):
    """Follow or unfollow another member (POST only)."""

    http_method_names = ["post"]

    def _safe_back_url(self, request, target_user):
        candidate = request.POST.get("next") or request.GET.get("next")
        referer = request.META.get("HTTP_REFERER")
        for url in (candidate, referer):
            if url and url_has_allowed_host_and_scheme(
                url,
                allowed_hosts={request.get_host()},
                require_https=request.is_secure(),
            ):
                return url
        return reverse("accounts:profile_public", args=[target_user.username])

    def post(self, request, username):
        target_user = get_object_or_404(User, username=username)
        back_url = self._safe_back_url(request, target_user)
        if target_user.pk == request.user.pk:
            messages.error(request, "You cannot follow yourself.")
            return HttpResponseRedirect(back_url)
        if toggle_follow(request.user, target_user):
            messages.success(request, f"Followed {target_user.username}.")
        else:
            messages.success(request, f"Unfollowed {target_user.username}.")
        return HttpResponseRedirect(back_url)


class FollowListView(ListView):
    """Shared paginated list of follow rows for one profile."""

    paginate_by = 20
    context_object_name = "follows"

    def get_profile_user(self):
        if not hasattr(self, "_profile_user"):
            self._profile_user = get_object_or_404(
                User, username=self.kwargs["username"]
            )
        return self._profile_user

    def get_person_field(self):
        """Name of the ``Follow`` field holding the listed member."""
        raise NotImplementedError

    def get_follow_queryset(self, profile_user):
        raise NotImplementedError

    def get_queryset(self):
        profile_user = self.get_profile_user()
        return (
            self.get_follow_queryset(profile_user)
            .select_related(self.get_person_field())
            .order_by("-created_at", "-pk")
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        profile_user = self.get_profile_user()
        person_field = self.get_person_field()
        person_ids = [
            getattr(follow, f"{person_field}_id") for follow in context["follows"]
        ]
        following_ids = set()
        if self.request.user.is_authenticated:
            following_ids = set(
                Follow.objects.filter(
                    follower=self.request.user,
                    following_id__in=person_ids,
                ).values_list("following_id", flat=True)
            )
        context["profile_user"] = profile_user
        context["following_ids"] = following_ids
        return context


class FollowersListView(FollowListView):
    """Public list of the members following a profile, 20 per page."""

    template_name = "social/followers_list.html"

    def get_person_field(self):
        return "follower"

    def get_follow_queryset(self, profile_user):
        return Follow.objects.filter(following=profile_user)


class FollowingListView(FollowListView):
    """Public list of the members a profile follows, 20 per page."""

    template_name = "social/following_list.html"

    def get_person_field(self):
        return "following"

    def get_follow_queryset(self, profile_user):
        return Follow.objects.filter(follower=profile_user)
