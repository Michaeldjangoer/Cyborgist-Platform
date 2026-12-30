"""URL routes for the follow system."""
from django.urls import path

from . import views

app_name = "social"

urlpatterns = [
    path(
        "follow/<str:username>/",
        views.FollowToggleView.as_view(),
        name="follow_toggle",
    ),
    path(
        "followers/<str:username>/",
        views.FollowersListView.as_view(),
        name="followers_list",
    ),
    path(
        "following/<str:username>/",
        views.FollowingListView.as_view(),
        name="following_list",
    ),
]
