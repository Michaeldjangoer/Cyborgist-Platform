"""Views for the courses MVP: course pages and their ordered lessons."""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Prefetch, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views import View
from django.views.decorators.http import require_GET, require_http_methods
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from .forms import CourseForm, LessonForm
from .models import Course, Lesson
from .video import get_video_embed


INSTRUCTOR_REQUIRED_MESSAGE = (
    "You need to become an instructor to create courses. It's free."
)


def can_create_courses(user):
    """Instructors and superusers may create new courses."""
    return bool(
        user.is_authenticated
        and (user.is_instructor or user.is_superuser)
    )


def can_manage_course(user, course):
    """Course creators and superusers may manage a course and its lessons."""
    return bool(
        user.is_authenticated
        and (user.is_superuser or course.created_by_id == user.pk)
    )


class CourseListView(ListView):
    """Public list of published courses, 20 per page, newest first."""

    model = Course
    template_name = "courses/course_list.html"
    context_object_name = "courses"
    paginate_by = 20

    def get_queryset(self):
        return (
            Course.objects.filter(is_published=True, is_hidden=False)
            .select_related("created_by")
            .order_by("-created_at")
        )


@login_required
@require_GET
def dashboard(request):
    """Instructor dashboard listing the signed-in member's own courses."""
    if not can_create_courses(request.user):
        messages.info(request, INSTRUCTOR_REQUIRED_MESSAGE)
        return redirect("courses:become_instructor")

    courses = list(
        Course.objects.filter(created_by=request.user)
        .select_related("created_by")
        .annotate(lesson_count=Count("lessons"))
        .order_by("-created_at")
    )
    total_lessons = sum(course.lesson_count for course in courses)
    published_courses = sum(1 for course in courses if course.is_published)
    return render(
        request,
        "courses/dashboard.html",
        {
            "courses": courses,
            "total_courses": len(courses),
            "total_lessons": total_lessons,
            "published_courses": published_courses,
        },
    )


@login_required
@require_http_methods(["GET", "POST"])
def become_instructor(request):
    """Let a signed-in member enable the instructor role on their account."""
    if request.user.is_instructor or request.user.is_superuser:
        return redirect("courses:dashboard")
    if request.method == "POST":
        request.user.is_instructor = True
        request.user.save(update_fields=["is_instructor"])
        messages.success(
            request,
            "You're now an instructor. Create your first course.",
        )
        return redirect("courses:dashboard")
    return render(request, "courses/become_instructor.html")


class CourseDetailView(DetailView):
    """Published courses are public; unpublished ones only for owner/staff."""

    model = Course
    template_name = "courses/course_detail.html"
    context_object_name = "course"

    def get_queryset(self):
        base_lessons = Lesson.objects.order_by("order", "id")
        user = self.request.user
        if user.is_authenticated and (user.is_staff or user.is_superuser):
            visible_lessons = base_lessons
        elif user.is_authenticated:
            # Lesson authoring is course-level; viewers who can see course see visible lessons,
            # but the lesson owner/staff path is handled in lesson detail. Here keep hidden
            # lessons out for normal viewers; course author is handled below via template/context.
            visible_lessons = base_lessons
        else:
            visible_lessons = base_lessons.filter(is_hidden=False)
        queryset = Course.objects.select_related("created_by").prefetch_related(
            Prefetch("lessons", queryset=visible_lessons)
        )
        if user.is_authenticated and (user.is_staff or user.is_superuser):
            return queryset
        if user.is_authenticated:
            # Authors can access their own hidden course via direct URL.
            return queryset.filter(
                Q(is_published=True, is_hidden=False) | Q(created_by=user)
            )
        return queryset.filter(is_published=True, is_hidden=False)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        context["can_manage"] = can_manage_course(user, self.object)
        lessons = list(self.object.lessons.all())
        if not (user.is_authenticated and (user.is_staff or user.is_superuser or self.object.created_by_id == user.pk)):
            lessons = [lesson for lesson in lessons if not lesson.is_hidden]
        context["visible_lessons"] = lessons
        return context


class CourseOwnerMixin(LoginRequiredMixin):
    """Resolve a course by slug and require its creator or a superuser."""

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        self.course = get_object_or_404(
            Course.objects.select_related("created_by"), slug=kwargs["slug"]
        )
        if not can_manage_course(request.user, self.course):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)


class CourseCreateView(LoginRequiredMixin, CreateView):
    """Instructors and superusers can create a course."""

    model = Course
    form_class = CourseForm
    template_name = "courses/course_form.html"
    extra_context = {
        "page_heading": "New course",
        "page_lead": (
            "Create a course for the Cyborgist community. You can keep it "
            "unpublished until it is ready."
        ),
        "submit_label": "Create course",
    }

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not can_create_courses(request.user):
            messages.info(request, INSTRUCTOR_REQUIRED_MESSAGE)
            return redirect("courses:become_instructor")
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["cancel_url"] = reverse("courses:list")
        return context

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        response = super().form_valid(form)
        messages.success(self.request, "Course created.")
        return response

    def get_success_url(self):
        return self.object.get_absolute_url()


class CourseUpdateView(CourseOwnerMixin, UpdateView):
    """Course creators and superusers can edit a course; its slug stays put."""

    model = Course
    form_class = CourseForm
    template_name = "courses/course_form.html"
    context_object_name = "course"
    extra_context = {
        "page_heading": "Edit course",
        "page_lead": (
            "Update the course details. The course URL stays the same even "
            "if the title changes."
        ),
        "submit_label": "Save changes",
    }

    def get_object(self, queryset=None):
        return self.course

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["cancel_url"] = self.course.get_absolute_url()
        return context

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Course updated.")
        return response

    def get_success_url(self):
        return self.object.get_absolute_url()


class CourseDeleteView(CourseOwnerMixin, View):
    """Delete a course via POST only (creator or superuser)."""

    http_method_names = ["post"]

    def post(self, request, slug):
        self.course.delete()
        messages.success(request, "Course deleted.")
        return redirect("courses:list")


class LessonCreateView(CourseOwnerMixin, CreateView):
    """Add a lesson to a course (creator or superuser)."""

    model = Lesson
    form_class = LessonForm
    template_name = "courses/lesson_form.html"
    extra_context = {
        "page_heading": "Add lesson",
        "page_lead": (
            "Add a lesson to this course. Use the order field to choose "
            "where it appears in the lesson list."
        ),
        "submit_label": "Create lesson",
    }

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["course"] = self.course
        context["cancel_url"] = self.course.get_absolute_url()
        return context

    def form_valid(self, form):
        form.instance.course = self.course
        response = super().form_valid(form)
        messages.success(self.request, "Lesson created.")
        return response

    def get_success_url(self):
        return reverse(
            "courses:lesson_detail",
            kwargs={"slug": self.course.slug, "pk": self.object.pk},
        )


class LessonUpdateView(CourseOwnerMixin, UpdateView):
    """Edit a lesson within its course (creator or superuser)."""

    model = Lesson
    form_class = LessonForm
    template_name = "courses/lesson_form.html"
    context_object_name = "lesson"
    extra_context = {
        "page_heading": "Edit lesson",
        "page_lead": "Update this lesson's content, order, or video link.",
        "submit_label": "Save changes",
    }

    def get_queryset(self):
        return Lesson.objects.filter(course=self.course).order_by("order", "id")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["course"] = self.course
        context["cancel_url"] = reverse(
            "courses:lesson_detail",
            kwargs={"slug": self.course.slug, "pk": self.object.pk},
        )
        return context

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "Lesson updated.")
        return response

    def get_success_url(self):
        return reverse(
            "courses:lesson_detail",
            kwargs={"slug": self.course.slug, "pk": self.object.pk},
        )


class LessonDeleteView(CourseOwnerMixin, View):
    """Delete a lesson via POST only (creator or superuser)."""

    http_method_names = ["post"]

    def post(self, request, slug, pk):
        lesson = get_object_or_404(Lesson, pk=pk, course=self.course)
        lesson.delete()
        messages.success(request, "Lesson deleted.")
        return redirect("courses:detail", slug=self.course.slug)


class LessonDetailView(DetailView):
    """A lesson is visible when its course is published or the viewer manages it."""

    model = Lesson
    template_name = "courses/lesson_detail.html"
    context_object_name = "lesson"

    def get_queryset(self):
        queryset = Lesson.objects.select_related(
            "course", "course__created_by"
        ).filter(course__slug=self.kwargs["slug"])
        user = self.request.user
        if user.is_authenticated and (user.is_staff or user.is_superuser):
            return queryset
        if user.is_authenticated:
            # Author/staff can access hidden lesson/course via direct URL.
            return queryset.filter(
                Q(course__is_published=True, course__is_hidden=False, is_hidden=False)
                | Q(course__created_by=user)
            )
        return queryset.filter(
            course__is_published=True,
            course__is_hidden=False,
            is_hidden=False,
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        lesson = self.object
        context["course"] = lesson.course
        context["video_embed"] = get_video_embed(lesson.video_url)
        context["can_manage"] = can_manage_course(self.request.user, lesson.course)
        return context
