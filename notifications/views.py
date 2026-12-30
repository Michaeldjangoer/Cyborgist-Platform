"""Views for the in-app notifications list and read actions."""
from django.contrib.auth.mixins import LoginRequiredMixin
from django.shortcuts import get_object_or_404, redirect
from django.views import View
from django.views.generic import ListView

from .models import Notification
from .services import mark_all_read, mark_read


class NotificationListView(LoginRequiredMixin, ListView):
    """The signed-in member's notifications, newest first, 20 per page."""

    model = Notification
    template_name = "notifications/notifications_list.html"
    context_object_name = "notifications"
    paginate_by = 20

    def get_queryset(self):
        return (
            Notification.objects.filter(recipient=self.request.user)
            .select_related("actor")
            .order_by("-created_at", "-pk")
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["has_unread"] = Notification.objects.filter(
            recipient=self.request.user, is_read=False
        ).exists()
        return context


class MarkNotificationReadView(LoginRequiredMixin, View):
    """Mark one of the signed-in member's notifications as read (POST only)."""

    http_method_names = ["post"]

    def post(self, request, pk):
        notification = get_object_or_404(
            Notification, pk=pk, recipient=request.user
        )
        mark_read(notification)
        return redirect("notifications:list")


class MarkAllNotificationsReadView(LoginRequiredMixin, View):
    """Mark all of the signed-in member's unread notifications as read."""

    http_method_names = ["post"]

    def post(self, request):
        mark_all_read(request.user)
        return redirect("notifications:list")
