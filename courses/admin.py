from django.contrib import admin

from .models import Course, Lesson


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("title", "category", "created_by", "is_published", "created_at")
    list_filter = ("is_published", "category", "created_at")
    search_fields = ("title", "description", "created_by__username")
    list_select_related = ("created_by",)
    prepopulated_fields = {"slug": ("title",)}
    readonly_fields = ("created_at", "updated_at")


@admin.register(Lesson)
class LessonAdmin(admin.ModelAdmin):
    list_display = ("title", "course", "order", "created_at")
    list_filter = ("course", "created_at")
    search_fields = ("title", "body", "course__title")
    list_select_related = ("course",)
    readonly_fields = ("created_at", "updated_at")
