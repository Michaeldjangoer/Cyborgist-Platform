from django.contrib import admin

from .models import Report


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ("reporter", "content_type", "content_id", "status", "created_at")
    list_filter = ("status", "content_type")
    search_fields = ("reporter__username", "reason")
    list_select_related = ("reporter", "resolved_by")
    readonly_fields = ("created_at", "resolved_at")
