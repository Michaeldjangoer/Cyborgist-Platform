from django.urls import path

from . import views

app_name = "feed"

urlpatterns = [
    path("", views.FeedListView.as_view(), name="list"),
    path("following/", views.FollowingFeedView.as_view(), name="following"),
    path("new/", views.PostCreateView.as_view(), name="create"),
    path(
        "<int:post_pk>/comments/new/",
        views.CommentCreateView.as_view(),
        name="comment_create",
    ),
    path(
        "<int:post_pk>/comments/<int:comment_pk>/edit/",
        views.CommentEditView.as_view(),
        name="comment_edit",
    ),
    path(
        "<int:post_pk>/comments/<int:comment_pk>/delete/",
        views.CommentDeleteView.as_view(),
        name="comment_delete",
    ),
    path(
        "<int:post_pk>/comments/<int:parent_pk>/reply/",
        views.CommentReplyCreateView.as_view(),
        name="comment_reply_create",
    ),
    path(
        "comments/<int:comment_pk>/like/",
        views.CommentLikeToggleView.as_view(),
        name="comment_like_toggle",
    ),
    path("<int:pk>/", views.PostDetailView.as_view(), name="detail"),
    path("<int:pk>/delete/", views.PostDeleteView.as_view(), name="delete"),
    path("<int:pk>/like/", views.LikeToggleView.as_view(), name="like_toggle"),
    # Backwards-compatible alias for links shipped in earlier phases. It
    # resolves to the real feed list at /feed/ without touching core/courses.
    path("", views.FeedListView.as_view(), name="placeholder"),
]
