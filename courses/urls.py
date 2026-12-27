from django.urls import path

from . import views

app_name = "courses"

urlpatterns = [
    path("", views.CourseListView.as_view(), name="list"),
    path("new/", views.CourseCreateView.as_view(), name="create"),
    path("<slug:slug>/", views.CourseDetailView.as_view(), name="detail"),
    path("<slug:slug>/edit/", views.CourseUpdateView.as_view(), name="edit"),
    path("<slug:slug>/delete/", views.CourseDeleteView.as_view(), name="delete"),
    path(
        "<slug:slug>/lessons/new/",
        views.LessonCreateView.as_view(),
        name="lesson_create",
    ),
    path(
        "<slug:slug>/lessons/<int:pk>/",
        views.LessonDetailView.as_view(),
        name="lesson_detail",
    ),
    path(
        "<slug:slug>/lessons/<int:pk>/edit/",
        views.LessonUpdateView.as_view(),
        name="lesson_edit",
    ),
    path(
        "<slug:slug>/lessons/<int:pk>/delete/",
        views.LessonDeleteView.as_view(),
        name="lesson_delete",
    ),
    # Alias kept so C0/C2 links using the old placeholder name still resolve.
    path("", views.CourseListView.as_view(), name="placeholder"),
]
