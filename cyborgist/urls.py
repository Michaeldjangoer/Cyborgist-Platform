"""Root URL configuration for Cyborgist.

Each feature app owns its own URLs and is mounted here.
"""
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("feed/", include("feed.urls")),
    path("", include("courses.urls")),
    path("social/", include("social.urls")),
    path("notifications/", include("notifications.urls")),
    path("search/", include("search.urls")),
    path("moderation/", include("moderation.urls")),
    path("", include("core.urls")),
]

# Serve uploaded media locally during development only. Render's disk is
# ephemeral; persistent media storage is future work.
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
