from django.urls import path

from . import views

app_name = "feed"

urlpatterns = [
    path("", views.FeedListView.as_view(), name="list"),
    path("following/", views.FollowingFeedView.as_view(), name="following"),
    path("new/", views.PostCreateView.as_view(), name="create"),
    path("<int:pk>/", views.PostDetailView.as_view(), name="detail"),
    path("<int:pk>/delete/", views.PostDeleteView.as_view(), name="delete"),
    path("<int:pk>/like/", views.LikeToggleView.as_view(), name="like_toggle"),
    # Backwards-compatible alias for links shipped in earlier phases. It
    # resolves to the real feed list at /feed/ without touching core/courses.
    path("", views.FeedListView.as_view(), name="placeholder"),
]
