"""Views for the core feed: list, detail, create, delete, and likes."""
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import Count
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views import View
from django.views.generic import CreateView, DetailView, ListView

from social.models import Follow

from .forms import PostForm
from .models import Like, Post


class FeedListView(ListView):
    """Public feed of the latest posts, 20 per page."""

    model = Post
    template_name = "feed/feed_list.html"
    context_object_name = "posts"
    paginate_by = 20

    def get_queryset(self):
        return (
            Post.objects.select_related("author")
            .annotate(like_count=Count("likes"))
            .order_by("-created_at")
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        liked_post_ids = set()
        if self.request.user.is_authenticated:
            liked_post_ids = set(
                Like.objects.filter(
                    user=self.request.user,
                    post__in=context["posts"],
                ).values_list("post_id", flat=True)
            )
        context["liked_post_ids"] = liked_post_ids
        context["active_feed"] = "all"
        return context


class FollowingFeedView(LoginRequiredMixin, ListView):
    """Posts from the members the signed-in user follows, 20 per page."""

    model = Post
    template_name = "feed/feed_following.html"
    context_object_name = "posts"
    paginate_by = 20

    def get_queryset(self):
        following_ids = Follow.objects.filter(
            follower=self.request.user
        ).values_list("following_id", flat=True)
        return (
            Post.objects.filter(author_id__in=following_ids)
            .select_related("author")
            .annotate(like_count=Count("likes"))
            .order_by("-created_at")
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        liked_post_ids = set(
            Like.objects.filter(
                user=self.request.user,
                post__in=context["posts"],
            ).values_list("post_id", flat=True)
        )
        context["liked_post_ids"] = liked_post_ids
        context["active_feed"] = "following"
        context["follows_anyone"] = Follow.objects.filter(
            follower=self.request.user
        ).exists()
        return context


class PostDetailView(DetailView):
    """Full view of a single post."""

    model = Post
    template_name = "feed/feed_detail.html"
    context_object_name = "post"

    def get_queryset(self):
        return (
            Post.objects.select_related("author")
            .annotate(like_count=Count("likes"))
            .order_by("-created_at")
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        liked_post_ids = set()
        if self.request.user.is_authenticated:
            if Like.objects.filter(
                user=self.request.user, post=self.object
            ).exists():
                liked_post_ids.add(self.object.pk)
        context["liked_post_ids"] = liked_post_ids
        return context


class PostCreateView(LoginRequiredMixin, CreateView):
    """Signed-in members can publish a post."""

    model = Post
    form_class = PostForm
    template_name = "feed/feed_create.html"

    def form_valid(self, form):
        form.instance.author = self.request.user
        response = super().form_valid(form)
        messages.success(self.request, "Post created.")
        return response

    def get_success_url(self):
        return reverse("feed:detail", kwargs={"pk": self.object.pk})


class PostDeleteView(LoginRequiredMixin, View):
    """Authors can delete their own posts via POST only."""

    http_method_names = ["post"]

    def post(self, request, pk):
        post = get_object_or_404(Post, pk=pk)
        if post.author_id != request.user.pk:
            raise PermissionDenied
        post.delete()
        messages.success(request, "Post deleted.")
        return redirect("feed:list")


class LikeToggleView(LoginRequiredMixin, View):
    """Like or unlike a post (POST only) and return to the previous page."""

    http_method_names = ["post"]

    def _safe_back_url(self, request):
        candidate = request.POST.get("next") or request.GET.get("next")
        referer = request.META.get("HTTP_REFERER")
        for url in (candidate, referer):
            if url and url_has_allowed_host_and_scheme(
                url,
                allowed_hosts={request.get_host()},
                require_https=request.is_secure(),
            ):
                return url
        return reverse("feed:list")

    def post(self, request, pk):
        post = get_object_or_404(Post, pk=pk)
        existing = Like.objects.filter(post=post, user=request.user).first()
        if existing is None:
            try:
                with transaction.atomic():
                    Like.objects.create(post=post, user=request.user)
            except IntegrityError:
                # A concurrent request created the same like first. Treat it
                # as already liked instead of failing with a server error.
                pass
        else:
            existing.delete()
        return HttpResponseRedirect(self._safe_back_url(request))
