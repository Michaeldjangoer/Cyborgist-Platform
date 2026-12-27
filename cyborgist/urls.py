"""Root URL configuration for Cyborgist.

Each feature app owns its own URLs and is mounted here.
"""
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("feed/", include("feed.urls")),
    path("courses/", include("courses.urls")),
    path("", include("core.urls")),
]
