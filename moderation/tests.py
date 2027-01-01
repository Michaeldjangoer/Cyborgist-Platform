from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from courses.models import Course, Lesson
from feed.models import Comment, Post
from moderation.models import Report


User = get_user_model()


def make_user(username, **extra):
    defaults = {"email": f"{username}@example.com", "password": "StrongPass123!"}
    defaults.update(extra)
    password = defaults.pop("password")
    return User.objects.create_user(username=username, password=password, **defaults)


def make_post(author, body="A post body", **extra):
    data = {"author": author, "body": body, "category": "general"}
    data.update(extra)
    return Post.objects.create(**data)


def make_comment(post, author, body="A comment body", **extra):
    data = {"post": post, "author": author, "body": body}
    data.update(extra)
    return Comment.objects.create(**data)


def make_course(author, title="Course title", **extra):
    data = {
        "title": title,
        "description": "A course description",
        "category": "general",
        "created_by": author,
        "is_published": True,
    }
    data.update(extra)
    return Course.objects.create(**data)


def make_lesson(course, title="Lesson title", **extra):
    data = {"course": course, "title": title, "body": "Lesson body", "order": 0}
    data.update(extra)
    return Lesson.objects.create(**data)


class ReportModelTests(TestCase):
    def setUp(self):
        self.user = make_user("alice")
        self.post = make_post(self.user)

    def test_report_str(self):
        report = Report.objects.create(
            reporter=self.user,
            content_type="post",
            content_id=self.post.pk,
            reason="spam",
        )
        self.assertIn("alice reported post", str(report))
        self.assertIn("pending", str(report))

    def test_duplicate_pending_report_constraint(self):
        Report.objects.create(
            reporter=self.user,
            content_type="post",
            content_id=self.post.pk,
            reason="spam",
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Report.objects.create(
                    reporter=self.user,
                    content_type="post",
                    content_id=self.post.pk,
                    reason="spam again",
                )

    def test_can_report_again_after_resolved(self):
        Report.objects.create(
            reporter=self.user,
            content_type="post",
            content_id=self.post.pk,
            reason="spam",
            status=Report.STATUS_RESOLVED,
        )
        report2 = Report.objects.create(
            reporter=self.user,
            content_type="post",
            content_id=self.post.pk,
            reason="spam again",
        )
        self.assertEqual(report2.status, Report.STATUS_PENDING)


class HiddenFieldDefaultsTests(TestCase):
    def test_hidden_defaults_false(self):
        user = make_user("alice")
        post = make_post(user)
        comment = make_comment(post, user)
        course = make_course(user)
        lesson = make_lesson(course)
        self.assertFalse(post.is_hidden)
        self.assertFalse(comment.is_hidden)
        self.assertFalse(course.is_hidden)
        self.assertFalse(lesson.is_hidden)


class ReportSubmissionTests(TestCase):
    def setUp(self):
        self.author = make_user("author")
        self.reporter = make_user("reporter")
        self.post = make_post(self.author)
        self.comment = make_comment(self.post, self.author)
        self.course = make_course(self.author)
        self.lesson = make_lesson(self.course)

    def test_login_required(self):
        url = reverse("moderation:report", args=["post", self.post.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_invalid_content_type_404(self):
        self.client.force_login(self.reporter)
        url = reverse("moderation:report", args=["user", self.author.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)

    def test_missing_target_404(self):
        self.client.force_login(self.reporter)
        url = reverse("moderation:report", args=["post", 999999])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 404)

    def test_get_report_form_for_post(self):
        self.client.force_login(self.reporter)
        url = reverse("moderation:report", args=["post", self.post.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Report content")

    def test_submit_report_for_all_types(self):
        self.client.force_login(self.reporter)
        targets = [
            ("post", self.post.pk),
            ("comment", self.comment.pk),
            ("course", self.course.pk),
            ("lesson", self.lesson.pk),
        ]
        for content_type, content_id in targets:
            url = reverse("moderation:report", args=[content_type, content_id])
            response = self.client.post(url, {"reason": f"Bad {content_type}"})
            self.assertEqual(response.status_code, 302)
            self.assertTrue(Report.objects.filter(
                reporter=self.reporter, content_type=content_type, content_id=content_id
            ).exists())

    def test_duplicate_pending_report_shows_message(self):
        Report.objects.create(
            reporter=self.reporter, content_type="post", content_id=self.post.pk, reason="old"
        )
        self.client.force_login(self.reporter)
        url = reverse("moderation:report", args=["post", self.post.pk])
        response = self.client.get(url)
        self.assertContains(response, "already reported")
        response2 = self.client.post(url, {"reason": "again"})
        self.assertEqual(response2.status_code, 200)
        self.assertEqual(Report.objects.filter(reporter=self.reporter, content_type="post", content_id=self.post.pk).count(), 1)

    def test_self_report_allowed(self):
        self.client.force_login(self.author)
        url = reverse("moderation:report", args=["post", self.post.pk])
        response = self.client.post(url, {"reason": "my own post needs review"})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Report.objects.filter(reporter=self.author, content_id=self.post.pk).exists())

    def test_reason_required(self):
        self.client.force_login(self.reporter)
        url = reverse("moderation:report", args=["post", self.post.pk])
        response = self.client.post(url, {"reason": "   "})
        self.assertEqual(response.status_code, 200)
        form = response.context["form"]
        self.assertIn("reason", form.errors)
        self.assertEqual(Report.objects.count(), 0)

    def test_reason_max_length(self):
        self.client.force_login(self.reporter)
        url = reverse("moderation:report", args=["post", self.post.pk])
        response = self.client.post(url, {"reason": "x" * 501})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Report.objects.count(), 0)


class ReportLinksTemplateTests(TestCase):
    def setUp(self):
        self.author = make_user("author")
        self.viewer = make_user("viewer")
        self.post = make_post(self.author)
        self.comment = make_comment(self.post, self.author)
        self.course = make_course(self.author)
        self.lesson = make_lesson(self.course)

    def test_report_links_visible_for_logged_in(self):
        self.client.force_login(self.viewer)
        r = self.client.get(reverse("feed:detail", args=[self.post.pk]))
        self.assertContains(r, reverse("moderation:report", args=["post", self.post.pk]))
        self.assertContains(r, reverse("moderation:report", args=["comment", self.comment.pk]))
        r = self.client.get(reverse("courses:detail", args=[self.course.slug]))
        self.assertContains(r, reverse("moderation:report", args=["course", self.course.pk]))
        r = self.client.get(reverse("courses:lesson_detail", args=[self.course.slug, self.lesson.pk]))
        self.assertContains(r, reverse("moderation:report", args=["lesson", self.lesson.pk]))

    def test_report_links_hidden_for_anonymous(self):
        r = self.client.get(reverse("feed:detail", args=[self.post.pk]))
        self.assertNotContains(r, reverse("moderation:report", args=["post", self.post.pk]))
        self.assertNotContains(r, reverse("moderation:report", args=["comment", self.comment.pk]))
        r = self.client.get(reverse("courses:detail", args=[self.course.slug]))
        self.assertNotContains(r, reverse("moderation:report", args=["course", self.course.pk]))


class ModerationQueueTests(TestCase):
    def setUp(self):
        self.staff = make_user("staff", is_staff=True)
        self.user = make_user("user")
        self.author = make_user("author")
        self.post = make_post(self.author)
        self.report = Report.objects.create(
            reporter=self.user, content_type="post", content_id=self.post.pk, reason="bad"
        )

    def test_queue_requires_login(self):
        response = self.client.get(reverse("moderation:queue"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/accounts/login/", response.url)

    def test_queue_forbidden_for_non_staff(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("moderation:queue"))
        self.assertEqual(response.status_code, 403)

    def test_queue_allowed_for_staff(self):
        self.client.force_login(self.staff)
        response = self.client.get(reverse("moderation:queue"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Moderation queue")

    def test_queue_filters(self):
        self.client.force_login(self.staff)
        Report.objects.create(
            reporter=self.user, content_type="post", content_id=self.post.pk, reason="resolved", status=Report.STATUS_RESOLVED
        )
        r = self.client.get(reverse("moderation:queue") + "?status=pending")
        self.assertContains(r, "bad")
        self.assertNotContains(r, "resolvedreason")
        r = self.client.get(reverse("moderation:queue") + "?status=resolved")
        self.assertContains(r, "resolved")

    def test_queue_pagination(self):
        self.client.force_login(self.staff)
        for i in range(25):
            Report.objects.create(
                reporter=self.user,
                content_type="post",
                content_id=self.post.pk,
                reason=f"dismissed-{i}",
                status=Report.STATUS_DISMISSED,
            )
        # 25 dismissed reports total (the default report in setUp is pending).
        r = self.client.get(reverse("moderation:queue") + "?status=dismissed")
        self.assertEqual(len(r.context["reports"]), 20)
        r2 = self.client.get(reverse("moderation:queue") + "?status=dismissed&page=2")
        self.assertEqual(len(r2.context["reports"]), 5)


class ModerationActionTests(TestCase):
    def setUp(self):
        self.staff = make_user("staff", is_staff=True)
        self.user = make_user("user")
        self.author = make_user("author")
        self.post = make_post(self.author)
        self.report = Report.objects.create(
            reporter=self.user, content_type="post", content_id=self.post.pk, reason="bad"
        )

    def test_hide_action(self):
        self.client.force_login(self.staff)
        response = self.client.post(reverse("moderation:hide", args=[self.report.pk]))
        self.assertEqual(response.status_code, 302)
        self.post.refresh_from_db()
        self.report.refresh_from_db()
        self.assertTrue(self.post.is_hidden)
        self.assertEqual(self.report.status, Report.STATUS_RESOLVED)
        self.assertEqual(self.report.resolved_by, self.staff)
        self.assertIsNotNone(self.report.resolved_at)

    def test_dismiss_action(self):
        self.client.force_login(self.staff)
        response = self.client.post(reverse("moderation:dismiss", args=[self.report.pk]))
        self.assertEqual(response.status_code, 302)
        self.post.refresh_from_db()
        self.report.refresh_from_db()
        self.assertFalse(self.post.is_hidden)
        self.assertEqual(self.report.status, Report.STATUS_DISMISSED)

    def test_delete_action_get_confirm_and_post(self):
        self.client.force_login(self.staff)
        url = reverse("moderation:delete", args=[self.report.pk])
        get_r = self.client.get(url)
        self.assertEqual(get_r.status_code, 200)
        self.assertContains(get_r, "Delete reported content")
        post_r = self.client.post(url)
        self.assertEqual(post_r.status_code, 302)
        self.assertFalse(Post.objects.filter(pk=self.post.pk).exists())
        self.report.refresh_from_db()
        self.assertEqual(self.report.status, Report.STATUS_RESOLVED)

    def test_actions_require_staff(self):
        self.client.force_login(self.user)
        for name in ["hide", "dismiss"]:
            r = self.client.post(reverse(f"moderation:{name}", args=[self.report.pk]))
            self.assertEqual(r.status_code, 403)
        r = self.client.post(reverse("moderation:delete", args=[self.report.pk]))
        self.assertEqual(r.status_code, 403)

    def test_actions_require_post(self):
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(reverse("moderation:hide", args=[self.report.pk])).status_code, 405)
        self.assertEqual(self.client.get(reverse("moderation:dismiss", args=[self.report.pk])).status_code, 405)


class HiddenVisibilityTests(TestCase):
    def setUp(self):
        self.staff = make_user("staff", is_staff=True)
        self.author = make_user("author")
        self.other = make_user("other")
        self.post = make_post(self.author, body="visible post")
        self.hidden_post = make_post(self.author, body="hidden post", is_hidden=True)
        self.course = make_course(self.author, title="Visible Course")
        self.hidden_course = make_course(self.author, title="Hidden Course", is_hidden=True)
        self.lesson = make_lesson(self.course, title="Visible lesson")
        self.hidden_lesson = make_lesson(self.course, title="Hidden lesson", is_hidden=True)

    def test_feed_list_excludes_hidden_posts(self):
        response = self.client.get(reverse("feed:list"))
        self.assertContains(response, "visible post")
        self.assertNotContains(response, "hidden post")

    def test_post_detail_hidden_404_for_other(self):
        self.client.force_login(self.other)
        response = self.client.get(reverse("feed:detail", args=[self.hidden_post.pk]))
        self.assertEqual(response.status_code, 404)

    def test_post_detail_hidden_visible_for_author_and_staff_with_badge(self):
        self.client.force_login(self.author)
        r = self.client.get(reverse("feed:detail", args=[self.hidden_post.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "[Hidden by moderator]")
        self.client.force_login(self.staff)
        r = self.client.get(reverse("feed:detail", args=[self.hidden_post.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "[Hidden by moderator]")

    def test_hidden_comment_visibility(self):
        visible = make_comment(self.hidden_post, self.other, body="normal comment")
        hidden = make_comment(self.hidden_post, self.other, body="secret hidden comment", is_hidden=True)
        # author sees placeholder
        self.client.force_login(self.author)
        r = self.client.get(reverse("feed:detail", args=[self.hidden_post.pk]))
        self.assertContains(r, "normal comment")
        self.assertContains(r, "[Comment hidden by moderator]")
        self.assertNotContains(r, "secret hidden comment")
        # other user cannot access hidden post at all
        self.client.force_login(self.other)
        r2 = self.client.get(reverse("feed:detail", args=[self.hidden_post.pk]))
        self.assertEqual(r2.status_code, 404)

    def test_hidden_comment_excluded_for_public_on_visible_post(self):
        visible_post = make_post(self.author, body="pub post")
        make_comment(visible_post, self.other, body="shown comment")
        make_comment(visible_post, self.other, body="hidden comment body", is_hidden=True)
        r = self.client.get(reverse("feed:detail", args=[visible_post.pk]))
        self.assertContains(r, "shown comment")
        self.assertNotContains(r, "hidden comment body")

    def test_course_list_excludes_hidden(self):
        r = self.client.get(reverse("courses:list"))
        self.assertContains(r, "Visible Course")
        self.assertNotContains(r, "Hidden Course")

    def test_course_detail_hidden_visibility(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse("courses:detail", args=[self.hidden_course.slug])).status_code, 404)
        self.client.force_login(self.author)
        r = self.client.get(reverse("courses:detail", args=[self.hidden_course.slug]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "[Hidden by moderator]")

    def test_lesson_detail_hidden_visibility(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse("courses:lesson_detail", args=[self.course.slug, self.hidden_lesson.pk])).status_code, 404)
        self.client.force_login(self.staff)
        r = self.client.get(reverse("courses:lesson_detail", args=[self.course.slug, self.hidden_lesson.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "[Hidden by moderator]")

    def test_lesson_detail_hidden_parent_course(self):
        lesson = make_lesson(self.hidden_course, title="Child lesson")
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse("courses:lesson_detail", args=[self.hidden_course.slug, lesson.pk])).status_code, 404)
        self.client.force_login(self.author)
        self.assertEqual(self.client.get(reverse("courses:lesson_detail", args=[self.hidden_course.slug, lesson.pk])).status_code, 200)

    def test_search_excludes_hidden(self):
        response = self.client.get(reverse("search:home"), {"q": "post", "type": "posts"})
        self.assertContains(response, "visible post")
        self.assertNotContains(response, "hidden post")
        response = self.client.get(reverse("search:home"), {"q": "Course", "type": "courses"})
        self.assertContains(response, "Visible Course")
        self.assertNotContains(response, "Hidden Course")

    def test_dashboard_shows_hidden_badge(self):
        self.client.force_login(self.author)
        # author needs instructor access (become instructor sets role)
        self.author.is_instructor = True
        self.author.save(update_fields=["is_instructor"])
        r = self.client.get(reverse("courses:dashboard"))
        self.assertContains(r, "Hidden Course")
        self.assertContains(r, "[Hidden]")

    def test_nav_moderation_link_staff_only(self):
        self.client.force_login(self.staff)
        r = self.client.get(reverse("feed:list"))
        self.assertContains(r, 'href="%s"' % reverse("moderation:queue"))
        self.client.force_login(self.other)
        r2 = self.client.get(reverse("feed:list"))
        self.assertNotContains(r2, 'href="%s"' % reverse("moderation:queue"))


class ModerationEndToEndTests(TestCase):
    def test_report_hide_hides_from_feed(self):
        author = make_user("author")
        reporter = make_user("reporter")
        staff = make_user("staff", is_staff=True)
        post = make_post(author, body="offensive post")
        self.client.force_login(reporter)
        self.client.post(reverse("moderation:report", args=["post", post.pk]), {"reason": "not allowed"})
        self.assertTrue(Report.objects.filter(content_type="post", content_id=post.pk).exists())
        self.client.force_login(staff)
        report = Report.objects.get(content_type="post", content_id=post.pk)
        self.client.post(reverse("moderation:hide", args=[report.pk]))
        r = self.client.get(reverse("feed:list"))
        self.assertNotContains(r, "offensive post")
        # direct URL for non-staff 404
        self.client.force_login(reporter)
        r2 = self.client.get(reverse("feed:detail", args=[post.pk]))
        self.assertEqual(r2.status_code, 404)
