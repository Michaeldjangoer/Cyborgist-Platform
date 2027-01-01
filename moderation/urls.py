from django.urls import path

from . import views

app_name = "moderation"

urlpatterns = [
    path("", views.ReportQueueView.as_view(), name="queue"),
    path(
        "report/<str:content_type>/<int:content_id>/",
        views.ReportCreateView.as_view(),
        name="report",
    ),
    path("<int:pk>/hide/", views.ReportHideView.as_view(), name="hide"),
    path("<int:pk>/dismiss/", views.ReportDismissView.as_view(), name="dismiss"),
    path("<int:pk>/delete/", views.ReportDeleteContentView.as_view(), name="delete"),
]
