from django.urls import path

from . import views

app_name = "courses"

urlpatterns = [
    path("dashboard/", views.dashboard, name="dashboard"),
    path(
        "dashboard/become-instructor/",
        views.become_instructor,
        name="become_instructor",
    ),
    path("courses/", views.CourseListView.as_view(), name="list"),
    path("courses/new/", views.CourseCreateView.as_view(), name="create"),
    path("courses/<slug:slug>/", views.CourseDetailView.as_view(), name="detail"),
    path(
        "courses/<slug:slug>/edit/",
        views.CourseUpdateView.as_view(),
        name="edit",
    ),
    path(
        "courses/<slug:slug>/delete/",
        views.CourseDeleteView.as_view(),
        name="delete",
    ),
    path(
        "courses/<slug:slug>/lessons/new/",
        views.LessonCreateView.as_view(),
        name="lesson_create",
    ),
    path(
        "courses/<slug:slug>/lessons/<int:pk>/",
        views.LessonDetailView.as_view(),
        name="lesson_detail",
    ),
    path(
        "courses/<slug:slug>/lessons/<int:pk>/edit/",
        views.LessonUpdateView.as_view(),
        name="lesson_edit",
    ),
    path(
        "courses/<slug:slug>/lessons/<int:pk>/delete/",
        views.LessonDeleteView.as_view(),
        name="lesson_delete",
    ),
    # Alias kept so C0/C2 links using the old placeholder name still resolve.
    path("courses/", views.CourseListView.as_view(), name="placeholder"),
]
