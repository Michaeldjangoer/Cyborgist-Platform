"""Public search across feed posts, published courses, and members."""
from django.contrib.auth import get_user_model
from django.core.paginator import EmptyPage, PageNotAnInteger, Paginator
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import render
from django.views.decorators.http import require_GET

from courses.models import Course
from feed.models import Like, Post

from .forms import (
    SEARCH_TYPE_CHOICES,
    SearchForm,
    normalize_search_type,
)

User = get_user_model()
RESULTS_PER_PAGE = 20
ALL_RESULTS_PER_SECTION = 5


def _post_results(query):
    return (
        Post.objects.select_related("author")
        .annotate(
            like_count=Count("likes", distinct=True),
            comment_count=Count("comments", filter=Q(is_hidden=False), distinct=True),
        )
        .filter(is_hidden=False, body__icontains=query)
        .order_by("-created_at")
    )


def _course_results(query):
    return (
        Course.objects.select_related("created_by")
        .filter(Q(title__icontains=query) | Q(description__icontains=query))
        .filter(is_published=True, is_hidden=False)
        .order_by("-created_at")
    )


def _user_results(query):
    return (
        User.objects.select_related("profile")
        .annotate(follower_count=Count("followers_set", distinct=True))
        .filter(
            Q(username__icontains=query) | Q(profile__bio__icontains=query)
        )
        .order_by("username")
    )


def _paginate(queryset, page_number):
    paginator = Paginator(queryset, RESULTS_PER_PAGE)
    try:
        return paginator.page(page_number or 1)
    except (PageNotAnInteger, EmptyPage):
        raise Http404("Search page not found.")


@require_GET
def search_home(request):
    """Render search results for the requested type (all by default)."""
    form = SearchForm(request.GET)
    query_valid = form.is_valid()
    if query_valid:
        query = form.cleaned_data["q"]
        active_type = form.cleaned_data["type"]
    else:
        query = (request.GET.get("q") or "").strip()
        active_type = form.cleaned_data.get("type") or normalize_search_type(
            request.GET.get("type")
        )

    has_query = query_valid and bool(query)
    context = {
        "form": form,
        "search_form": form,
        "q": query,
        "query": query,
        "active_type": active_type,
        "search_type": active_type,
        "search_types": SEARCH_TYPE_CHOICES,
        "has_query": has_query,
        "query_error": bool(form.errors),
        "posts": [],
        "courses": [],
        "users": [],
        "post_count": 0,
        "course_count": 0,
        "user_count": 0,
        "total_results": 0,
        "liked_post_ids": set(),
    }

    if not has_query:
        return render(request, "search/search.html", context)

    if active_type == "all":
        post_queryset = _post_results(query)
        course_queryset = _course_results(query)
        user_queryset = _user_results(query)
        post_count = post_queryset.count()
        course_count = course_queryset.count()
        user_count = user_queryset.count()
        context.update(
            {
                "posts": list(post_queryset[:ALL_RESULTS_PER_SECTION]),
                "courses": list(course_queryset[:ALL_RESULTS_PER_SECTION]),
                "users": list(user_queryset[:ALL_RESULTS_PER_SECTION]),
                "post_count": post_count,
                "course_count": course_count,
                "user_count": user_count,
                "total_results": post_count + course_count + user_count,
            }
        )
    elif active_type == "posts":
        page_obj = _paginate(_post_results(query), request.GET.get("page"))
        context.update(
            {
                "page_obj": page_obj,
                "posts": page_obj,
                "post_count": page_obj.paginator.count,
                "total_results": page_obj.paginator.count,
            }
        )
    elif active_type == "courses":
        page_obj = _paginate(_course_results(query), request.GET.get("page"))
        context.update(
            {
                "page_obj": page_obj,
                "courses": page_obj,
                "course_count": page_obj.paginator.count,
                "total_results": page_obj.paginator.count,
            }
        )
    elif active_type == "users":
        page_obj = _paginate(_user_results(query), request.GET.get("page"))
        context.update(
            {
                "page_obj": page_obj,
                "users": page_obj,
                "user_count": page_obj.paginator.count,
                "total_results": page_obj.paginator.count,
            }
        )

    displayed_posts = list(context["posts"])
    if request.user.is_authenticated and displayed_posts:
        context["liked_post_ids"] = set(
            Like.objects.filter(
                user=request.user, post__in=displayed_posts
            ).values_list("post_id", flat=True)
        )

    return render(request, "search/search.html", context)
