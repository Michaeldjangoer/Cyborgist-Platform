"""Views for the core feed: list, detail, comments, create, delete, and likes."""
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.db.models import Count, Prefetch, Q
from django.http import Http404, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.template.response import TemplateResponse
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views import View
from django.views.generic import CreateView, DetailView, ListView

from social.models import Follow

from .forms import CommentForm, PostForm
from .models import Comment, CommentLike, Like, Post


def _annotated_posts(*, include_hidden=False):
    """Posts with author data and distinct like/comment counts (no N+1)."""
    qs = Post.objects.select_related("author").annotate(
        like_count=Count("likes", distinct=True),
        comment_count=Count("comments", filter=Q(is_hidden=False), distinct=True),
    )
    if not include_hidden:
        qs = qs.filter(is_hidden=False)
    return qs


def _annotated_posts_for_detail(user):
    """Posts visible on detail pages (hidden posts only for author/staff)."""
    qs = Post.objects.select_related("author").annotate(
        like_count=Count("likes", distinct=True),
        comment_count=Count("comments", filter=Q(is_hidden=False), distinct=True),
    )
    if user.is_authenticated and (user.is_staff or user.is_superuser):
        return qs
    if user.is_authenticated:
        return qs.filter(Q(is_hidden=False) | Q(author=user))
    return qs.filter(is_hidden=False)


def _visible_comments_qs(user, post, *, parent=None):
    """Comments visible to the viewer, annotated for rendering."""
    qs = (
        Comment.objects.filter(post=post, parent=parent)
        .select_related("author")
        .annotate(like_count=Count("likes", distinct=True))
        .order_by("created_at", "id")
    )
    if user.is_authenticated and (user.is_staff or user.is_superuser or post.author_id == user.pk):
        return qs
    if user.is_authenticated:
        return qs.filter(Q(is_hidden=False) | Q(author=user))
    return qs.filter(is_hidden=False)


def _post_detail_context(request, post, comment_form=None, *, reply_form=None, reply_parent_pk=None):
    """Context shared by the post detail page and invalid comment/reply posts."""
    liked_post_ids = set()
    liked_comment_ids = set()
    if request.user.is_authenticated:
        if Like.objects.filter(user=request.user, post=post).exists():
            liked_post_ids.add(post.pk)
        liked_comment_ids = set(
            CommentLike.objects.filter(user=request.user, comment__post=post).values_list(
                "comment_id", flat=True
            )
        )

    top_level = list(_visible_comments_qs(request.user, post, parent=None))
    parent_ids = [comment.pk for comment in top_level]

    replies_qs = (
        Comment.objects.filter(post=post, parent_id__in=parent_ids)
        .select_related("author")
        .annotate(like_count=Count("likes", distinct=True))
        .order_by("created_at", "id")
    )
    user = request.user
    if user.is_authenticated and (user.is_staff or user.is_superuser or post.author_id == user.pk):
        pass
    elif user.is_authenticated:
        replies_qs = replies_qs.filter(Q(is_hidden=False) | Q(author=user))
    else:
        replies_qs = replies_qs.filter(is_hidden=False)

    replies_by_parent = {}
    for reply in replies_qs:
        replies_by_parent.setdefault(reply.parent_id, []).append(reply)
    for comment in top_level:
        comment.visible_replies = replies_by_parent.get(comment.pk, [])

    total_comment_count = len(top_level) + sum(len(c.visible_replies) for c in top_level)

    return {
        "post": post,
        "liked_post_ids": liked_post_ids,
        "liked_comment_ids": liked_comment_ids,
        "comments": top_level,
        "comment_count_total": total_comment_count,
        "comment_form": comment_form if comment_form is not None else CommentForm(),
        "reply_form": reply_form,  # bound form when a specific reply has errors
        "reply_parent_pk": reply_parent_pk,
        "default_reply_form": CommentForm(),
    }


class FeedListView(ListView):
    """Public feed of the latest posts, 20 per page."""

    model = Post
    template_name = "feed/feed_list.html"
    context_object_name = "posts"
    paginate_by = 20

    def get_queryset(self):
        return _annotated_posts().order_by("-created_at")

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
            _annotated_posts()
            .filter(author_id__in=following_ids)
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
        return _annotated_posts_for_detail(self.request.user).order_by("-created_at")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(_post_detail_context(self.request, self.object))
        return context


class CommentCreateView(LoginRequiredMixin, View):
    """Create a top-level comment on a post (POST only)."""

    http_method_names = ["post"]

    def post(self, request, post_pk):
        post = get_object_or_404(_annotated_posts_for_detail(request.user), pk=post_pk)
        if post.is_hidden and not (request.user.is_staff or request.user.is_superuser or post.author_id == request.user.pk):
            raise PermissionDenied
        form = CommentForm(request.POST)
        if form.is_valid():
            comment = form.save(commit=False)
            comment.post = post
            comment.author = request.user
            comment.parent = None
            comment.save()
            from notifications.services import notify

            notify(
                recipient=post.author,
                actor=request.user,
                verb="comment",
                target_url=f"/feed/{post.pk}/#comment-{comment.pk}",
                message=f"{request.user.username} commented on your post",
            )
            messages.success(request, "Comment posted.")
            return redirect(
                reverse("feed:detail", kwargs={"pk": post.pk})
                + f"#comment-{comment.pk}"
            )
        context = _post_detail_context(request, post, comment_form=form)
        return TemplateResponse(request, "feed/feed_detail.html", context)


class CommentReplyCreateView(LoginRequiredMixin, View):
    """Create a reply to a top-level comment (POST only, 2 levels max)."""

    http_method_names = ["post"]

    def post(self, request, post_pk, parent_pk):
        post = get_object_or_404(_annotated_posts_for_detail(request.user), pk=post_pk)
        if post.is_hidden and not (request.user.is_staff or request.user.is_superuser or post.author_id == request.user.pk):
            raise PermissionDenied

        parent = get_object_or_404(Comment.objects.select_related("author"), pk=parent_pk, post=post)
        if parent.is_hidden:
            raise Http404
        if parent.parent_id is not None:
            messages.error(request, "You can't reply to a reply.")
            return redirect(
                reverse("feed:detail", kwargs={"pk": post.pk}) + f"#comment-{parent.pk}"
            )

        form = CommentForm(request.POST)
        if form.is_valid():
            reply = form.save(commit=False)
            reply.post = post
            reply.author = request.user
            reply.parent = parent
            reply.save()
            from notifications.services import notify

            notify(
                recipient=parent.author,
                actor=request.user,
                verb="comment",
                target_url=f"/feed/{post.pk}/#comment-{reply.pk}",
                message=f"{request.user.username} replied to your comment",
            )
            messages.success(request, "Reply posted.")
            return redirect(
                reverse("feed:detail", kwargs={"pk": post.pk}) + f"#comment-{reply.pk}"
            )

        context = _post_detail_context(
            request,
            post,
            comment_form=CommentForm(),
            reply_form=form,
            reply_parent_pk=parent.pk,
        )
        return TemplateResponse(request, "feed/feed_detail.html", context)


class CommentEditView(LoginRequiredMixin, View):
    """Comment authors (or superusers) can edit their comment."""

    def _get_comment(self, request, post_pk, comment_pk):
        comment = get_object_or_404(
            Comment.objects.select_related("post", "author", "post__author"),
            pk=comment_pk,
            post_id=post_pk,
        )
        if comment.author_id != request.user.pk and not request.user.is_superuser:
            raise PermissionDenied
        return comment

    def get(self, request, post_pk, comment_pk):
        comment = self._get_comment(request, post_pk, comment_pk)
        form = CommentForm(instance=comment)
        return render(
            request,
            "feed/comment_form.html",
            {"comment": comment, "post": comment.post, "form": form},
        )

    def post(self, request, post_pk, comment_pk):
        comment = self._get_comment(request, post_pk, comment_pk)
        form = CommentForm(request.POST, instance=comment)
        if form.is_valid():
            form.save()
            messages.success(request, "Comment updated.")
            return redirect(
                reverse("feed:detail", kwargs={"pk": comment.post_id})
                + f"#comment-{comment.pk}"
            )
        return render(
            request,
            "feed/comment_form.html",
            {"comment": comment, "post": comment.post, "form": form},
        )


class CommentDeleteView(LoginRequiredMixin, View):
    """Comment author, post author, or superuser can delete via POST only."""

    http_method_names = ["post"]

    def post(self, request, post_pk, comment_pk):
        comment = get_object_or_404(
            Comment.objects.select_related("post"),
            pk=comment_pk,
            post_id=post_pk,
        )
        can_delete = (
            comment.author_id == request.user.pk
            or comment.post.author_id == request.user.pk
            or request.user.is_superuser
        )
        if not can_delete:
            raise PermissionDenied
        post_id = comment.post_id
        comment.delete()
        messages.success(request, "Comment deleted.")
        return redirect("feed:detail", pk=post_id)


class CommentLikeToggleView(LoginRequiredMixin, View):
    """Like or unlike a comment (POST only) and return to its anchor."""

    http_method_names = ["post"]

    def post(self, request, comment_pk):
        comment = get_object_or_404(Comment, pk=comment_pk)
        existing = CommentLike.objects.filter(
            comment=comment, user=request.user
        ).first()
        if existing is None:
            try:
                with transaction.atomic():
                    CommentLike.objects.create(comment=comment, user=request.user)
            except IntegrityError:
                # A concurrent request created the same like first. Treat it
                # as already liked instead of failing with a server error.
                pass
        else:
            existing.delete()
        # Comment likes are lightweight: no flash message and no notification.
        return redirect(
            f"{reverse('feed:detail', args=[comment.post_id])}#comment-{comment.pk}"
        )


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
        if post.is_hidden and not (request.user.is_staff or request.user.is_superuser or post.author_id == request.user.pk):
            raise Http404
        existing = Like.objects.filter(post=post, user=request.user).first()
        if existing is None:
            created_like = False
            try:
                with transaction.atomic():
                    Like.objects.create(post=post, user=request.user)
                    created_like = True
            except IntegrityError:
                # A concurrent request created the same like first. Treat it
                # as already liked instead of failing with a server error.
                pass
            if created_like:
                from notifications.services import notify

                notify(
                    recipient=post.author,
                    actor=request.user,
                    verb="like",
                    target_url=f"/feed/{post.pk}/",
                    message=f"{request.user.username} liked your post",
                )
        else:
            existing.delete()
        return HttpResponseRedirect(self._safe_back_url(request))
