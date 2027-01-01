from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views import View
from django.views.generic import ListView

from .forms import ReportForm
from .models import Report
from .services import (
    VALID_CONTENT_TYPES,
    can_moderate,
    can_report,
    delete_target,
    get_target,
    hide_target,
    target_detail_url,
    target_preview,
)


class StaffRequiredMixin(LoginRequiredMixin):
    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return self.handle_no_permission()
        if not can_moderate(request.user):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)


def _safe_back_url(request, fallback):
    candidate = request.POST.get("next") or request.GET.get("next")
    for url in (candidate, request.META.get("HTTP_REFERER")):
        if url and url_has_allowed_host_and_scheme(
            url,
            allowed_hosts={request.get_host()},
            require_https=request.is_secure(),
        ):
            return url
    return fallback


class ReportCreateView(LoginRequiredMixin, View):
    """Submit a report against a post/comment/course/lesson."""

    template_name = "moderation/report_form.html"

    def _get_target_or_404(self, content_type, content_id):
        if content_type not in VALID_CONTENT_TYPES:
            raise Http404
        target = get_target(content_type, content_id)
        if target is None:
            raise Http404
        return target

    def get(self, request, content_type, content_id):
        target = self._get_target_or_404(content_type, content_id)
        already_reported = not can_report(request.user, content_type, content_id)
        form = None if already_reported else ReportForm()
        return render(
            request,
            self.template_name,
            {
                "form": form,
                "content_type": content_type,
                "content_id": content_id,
                "target": target,
                "target_preview": target_preview(target, content_type),
                "target_url": target_detail_url(target, content_type),
                "already_reported": already_reported,
            },
        )

    def post(self, request, content_type, content_id):
        target = self._get_target_or_404(content_type, content_id)
        if not can_report(request.user, content_type, content_id):
            # Race-safe fallback: unique partial constraint also protects.
            return render(
                request,
                self.template_name,
                {
                    "form": None,
                    "content_type": content_type,
                    "content_id": content_id,
                    "target": target,
                    "target_preview": target_preview(target, content_type),
                    "target_url": target_detail_url(target, content_type),
                    "already_reported": True,
                },
            )
        form = ReportForm(request.POST)
        if form.is_valid():
            report = form.save(commit=False)
            report.reporter = request.user
            report.content_type = content_type
            report.content_id = content_id
            report.status = Report.STATUS_PENDING
            try:
                with transaction.atomic():
                    report.save()
            except IntegrityError:
                return render(
                    request,
                    self.template_name,
                    {
                        "form": None,
                        "content_type": content_type,
                        "content_id": content_id,
                        "target": target,
                        "target_preview": target_preview(target, content_type),
                        "target_url": target_detail_url(target, content_type),
                        "already_reported": True,
                    },
                )
            messages.success(request, "Report submitted. A moderator will review it.")
            return redirect(target_detail_url(target, content_type) or "core:home")
        return render(
            request,
            self.template_name,
            {
                "form": form,
                "content_type": content_type,
                "content_id": content_id,
                "target": target,
                "target_preview": target_preview(target, content_type),
                "target_url": target_detail_url(target, content_type),
                "already_reported": False,
            },
        )


class ReportQueueView(StaffRequiredMixin, ListView):
    """Staff moderation queue for user reports."""

    model = Report
    template_name = "moderation/report_queue.html"
    context_object_name = "reports"
    paginate_by = 20

    def get_queryset(self):
        status = (self.request.GET.get("status") or "pending").lower()
        qs = Report.objects.select_related("reporter", "resolved_by")
        if status in {Report.STATUS_PENDING, Report.STATUS_RESOLVED, Report.STATUS_DISMISSED}:
            qs = qs.filter(status=status)
        elif status == "all":
            pass
        else:
            status = "pending"
            qs = qs.filter(status=Report.STATUS_PENDING)
        self.active_status = status
        return qs.order_by("-created_at")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        reports = list(context["reports"])
        for report in reports:
            target = get_target(report.content_type, report.content_id)
            report.target_obj = target
            report.target_preview = target_preview(target, report.content_type)
            report.target_url = target_detail_url(target, report.content_type)
        context["active_status"] = getattr(self, "active_status", "pending")
        context["status_tabs"] = [
            ("pending", "Pending"),
            ("resolved", "Resolved"),
            ("dismissed", "Dismissed"),
            ("all", "All"),
        ]
        return context


class ReportHideView(StaffRequiredMixin, View):
    http_method_names = ["post"]

    def post(self, request, pk):
        report = get_object_or_404(Report, pk=pk)
        hide_target(report.content_type, report.content_id)
        report.status = Report.STATUS_RESOLVED
        report.resolved_by = request.user
        report.resolved_at = timezone.now()
        report.save(update_fields=["status", "resolved_by", "resolved_at"])
        messages.success(request, "Content hidden and report resolved.")
        return redirect(_safe_back_url(request, reverse("moderation:queue")))


class ReportDismissView(StaffRequiredMixin, View):
    http_method_names = ["post"]

    def post(self, request, pk):
        report = get_object_or_404(Report, pk=pk)
        report.status = Report.STATUS_DISMISSED
        report.resolved_by = request.user
        report.resolved_at = timezone.now()
        report.save(update_fields=["status", "resolved_by", "resolved_at"])
        messages.success(request, "Report dismissed.")
        return redirect(_safe_back_url(request, reverse("moderation:queue")))


class ReportDeleteContentView(StaffRequiredMixin, View):
    template_name = "moderation/report_delete_confirm.html"

    def get(self, request, pk):
        report = get_object_or_404(Report.objects.select_related("reporter"), pk=pk)
        target = get_target(report.content_type, report.content_id)
        return render(
            request,
            self.template_name,
            {
                "report": report,
                "target": target,
                "target_preview": target_preview(target, report.content_type),
                "target_url": target_detail_url(target, report.content_type),
            },
        )

    def post(self, request, pk):
        report = get_object_or_404(Report, pk=pk)
        delete_target(report.content_type, report.content_id)
        report.status = Report.STATUS_RESOLVED
        report.resolved_by = request.user
        report.resolved_at = timezone.now()
        report.save(update_fields=["status", "resolved_by", "resolved_at"])
        messages.success(request, "Content deleted and report resolved.")
        return redirect(_safe_back_url(request, reverse("moderation:queue")))
