from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("", views.home, name="home"),
    path("about/", views.about, name="about"),
    path("support/", views.support, name="support"),
    path("carender/", views.subbrand, {"slug": "carender"}, name="carender"),
    path("caromputer/", views.subbrand, {"slug": "caromputer"}, name="caromputer"),
]
