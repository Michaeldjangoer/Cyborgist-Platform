from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from .models import Notification
from .services import mark_all_read, mark_read, notify, unread_count

User = get_user_model()


def make_user(username):
    """Create a user with an unusable password (tests use force_login)."""
    return User.objects.create_user(
        username=username, email=f"{username}@example.com"
    )


def make_notification(recipient, actor, **extra):
    data = {
        "recipient": recipient,
        "actor": actor,
        "verb": Notification.VERB_FOLLOW,
        "target_url": f"/accounts/u/{actor.username}/",
        "message": f"{actor.username} followed you",
    }
    data.update(extra)
    return Notification.objects.create(**data)


class NotificationModelTests(TestCase):
    def setUp(self):
        self.ada = make_user("ada")
        self.grace = make_user("grace")

    def test_notification_can_be_created_with_defaults(self):
        notification = make_notification(
            self.ada,
            self.grace,
            verb=Notification.VERB_LIKE,
            target_url="/feed/7/",
            message="grace liked your post",
        )

        self.assertEqual(notification.recipient, self.ada)
        self.assertEqual(notification.actor, self.grace)
        self.assertEqual(notification.verb, "like")
        self.assertEqual(notification.target_url, "/feed/7/")
        self.assertEqual(notification.message, "grace liked your post")
        self.assertFalse(notification.is_read)
        self.assertIsNotNone(notification.created_at)

    def test_str_reads_actor_verb_and_recipient(self):
        notification = make_notification(
            self.ada, self.grace, verb=Notification.VERB_COMMENT
        )

        self.assertEqual(str(notification), "grace comment -> ada")

    def test_default_ordering_is_newest_first(self):
        first = make_notification(self.ada, self.grace)
        second = make_notification(self.ada, self.grace, verb="like")
        base = timezone.now()
        Notification.objects.filter(pk=first.pk).update(
            created_at=base - timedelta(minutes=5)
        )
        Notification.objects.filter(pk=second.pk).update(created_at=base)

        self.assertEqual(list(Notification.objects.all()), [second, first])

    def test_notifications_cascade_when_recipient_or_actor_is_deleted(self):
        linus = make_user("linus")
        first = make_notification(self.ada, self.grace)
        second = make_notification(self.grace, self.ada)
        third = make_notification(self.grace, linus)
        self.ada.delete()

        self.assertFalse(Notification.objects.filter(pk=first.pk).exists())
        self.assertFalse(Notification.objects.filter(pk=second.pk).exists())
        self.assertTrue(Notification.objects.filter(pk=third.pk).exists())

    def test_related_names_expose_received_and_acted_notifications(self):
        received = make_notification(self.ada, self.grace)
        acted = make_notification(self.grace, self.ada)

        self.assertEqual(list(self.ada.notifications.all()), [received])
        self.assertEqual(list(self.ada.acted_notifications.all()), [acted])

    def test_verb_choices_are_limited_to_supported_verbs(self):
        self.assertEqual(
            dict(Notification.VERB_CHOICES),
            {"follow": "Follow", "like": "Like", "comment": "Comment"},
        )


class NotificationServicesTests(TestCase):
    def setUp(self):
        self.ada = make_user("ada")
        self.grace = make_user("grace")
        self.linus = make_user("linus")

    def test_notify_creates_notification_and_returns_it(self):
        notification = notify(
            recipient=self.ada,
            actor=self.grace,
            verb="follow",
            target_url="/accounts/u/grace/",
            message="grace followed you",
        )

        self.assertIsNotNone(notification)
        self.assertEqual(Notification.objects.count(), 1)
        self.assertEqual(notification.recipient, self.ada)
        self.assertEqual(notification.actor, self.grace)
        self.assertEqual(notification.verb, "follow")
        self.assertEqual(notification.target_url, "/accounts/u/grace/")
        self.assertEqual(notification.message, "grace followed you")
        self.assertFalse(notification.is_read)

    def test_notify_skips_self_notifications(self):
        result = notify(
            recipient=self.ada,
            actor=self.ada,
            verb="like",
            target_url="/feed/1/",
            message="ada liked your post",
        )

        self.assertIsNone(result)
        self.assertEqual(Notification.objects.count(), 0)

    def test_notify_skips_self_by_primary_key(self):
        result = notify(
            recipient=self.ada,
            actor=User.objects.get(pk=self.ada.pk),
            verb="comment",
            target_url="/feed/1/#comment-1",
            message="ada commented on your post",
        )

        self.assertIsNone(result)
        self.assertEqual(Notification.objects.count(), 0)

    def test_notify_allows_duplicates_for_now(self):
        for _index in range(2):
            notify(
                recipient=self.ada,
                actor=self.grace,
                verb="follow",
                target_url="/accounts/u/grace/",
                message="grace followed you",
            )

        self.assertEqual(Notification.objects.count(), 2)

    def test_unread_count_counts_only_unread_for_user(self):
        make_notification(self.ada, self.grace)
        make_notification(self.ada, self.linus)
        make_notification(self.ada, self.grace, is_read=True)
        make_notification(self.grace, self.ada)

        self.assertEqual(unread_count(self.ada), 2)
        self.assertEqual(unread_count(self.grace), 1)
        self.assertEqual(unread_count(self.linus), 0)

    def test_unread_count_returns_zero_for_anonymous(self):
        self.assertEqual(unread_count(None), 0)

    def test_mark_read_updates_only_target_and_is_idempotent(self):
        notification = make_notification(self.ada, self.grace)
        other = make_notification(self.ada, self.linus)

        result = mark_read(notification)

        self.assertEqual(result, notification)
        notification.refresh_from_db()
        other.refresh_from_db()
        self.assertTrue(notification.is_read)
        self.assertFalse(other.is_read)
        self.assertEqual(unread_count(self.ada), 1)

        again = mark_read(notification)
        again.refresh_from_db()
        self.assertTrue(again.is_read)

    def test_mark_all_read_updates_only_users_unread_and_returns_count(self):
        first = make_notification(self.ada, self.grace)
        second = make_notification(self.ada, self.linus)
        already_read = make_notification(self.ada, self.grace, is_read=True)
        other_user = make_notification(self.grace, self.ada)

        updated = mark_all_read(self.ada)

        self.assertEqual(updated, 2)
        for notification in (first, second, already_read):
            notification.refresh_from_db()
            self.assertTrue(notification.is_read)
        other_user.refresh_from_db()
        self.assertFalse(other_user.is_read)
        self.assertEqual(unread_count(self.ada), 0)
        self.assertEqual(unread_count(self.grace), 1)

    def test_mark_all_read_returns_zero_for_anonymous(self):
        self.assertEqual(mark_all_read(None), 0)


class NotificationListViewTests(TestCase):
    def setUp(self):
        self.recipient = make_user("ada")
        self.actor = make_user("grace")
        self.other = make_user("linus")
        self.url = reverse("notifications:list")
        self.login_url = reverse("accounts:login")
        self.client.force_login(self.recipient)

    def test_anonymous_get_redirects_to_login(self):
        self.client.logout()

        response = self.client.get(self.url)

        self.assertRedirects(response, f"{self.login_url}?next={self.url}")

    def test_empty_state_is_shown(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(
            response, "notifications/notifications_list.html"
        )
        self.assertContains(response, "No notifications yet.")
        self.assertNotContains(response, "Mark all as read")

    def test_lists_only_own_notifications_newest_first_with_links(self):
        older = make_notification(self.recipient, self.actor)
        newer = make_notification(
            self.recipient,
            self.other,
            verb="comment",
            target_url="/feed/9/#comment-4",
            message="linus commented on your post",
        )
        make_notification(self.other, self.actor)
        base = timezone.now()
        Notification.objects.filter(pk=older.pk).update(
            created_at=base - timedelta(hours=1)
        )
        Notification.objects.filter(pk=newer.pk).update(created_at=base)

        response = self.client.get(self.url)

        self.assertEqual(
            list(response.context["notifications"]), [newer, older]
        )
        html = response.content.decode()
        self.assertLess(html.index("linus commented"), html.index("grace followed"))
        self.assertContains(response, "grace")
        self.assertContains(response, "grace followed you")
        self.assertContains(response, 'href="/accounts/u/grace/"')
        self.assertContains(response, 'href="/feed/9/#comment-4"')
        self.assertContains(response, "notification-date")

    def test_unread_rows_are_distinct_and_offer_mark_read(self):
        unread = make_notification(self.recipient, self.actor)
        read = make_notification(
            self.recipient,
            self.other,
            verb="like",
            target_url="/feed/3/",
            message="linus liked your post",
            is_read=True,
        )

        response = self.client.get(self.url)

        self.assertContains(response, 'class="notification-row is-unread"')
        self.assertContains(response, 'class="notification-row"')
        self.assertContains(
            response,
            f'action="{reverse("notifications:mark_read", args=[unread.pk])}"',
        )
        self.assertNotContains(
            response,
            f'action="{reverse("notifications:mark_read", args=[read.pk])}"',
        )
        self.assertContains(response, "Mark as read")

    def test_mark_all_control_appears_only_when_unread_exists(self):
        make_notification(self.recipient, self.actor, is_read=True)

        read_only = self.client.get(self.url)
        self.assertNotContains(read_only, "Mark all as read")

        make_notification(self.recipient, self.actor)
        with_unread = self.client.get(self.url)
        self.assertContains(with_unread, "Mark all as read")
        self.assertContains(
            with_unread,
            f'action="{reverse("notifications:mark_all_read")}"',
        )

    def test_notifications_are_paginated_twenty_per_page(self):
        for index in range(21):
            make_notification(
                self.recipient,
                self.actor,
                message=f"Notification number {index}",
            )

        first_page = self.client.get(self.url)
        second_page = self.client.get(self.url, {"page": 2})

        self.assertEqual(len(first_page.context["notifications"]), 20)
        self.assertEqual(len(second_page.context["notifications"]), 1)
        self.assertContains(first_page, "Page 1 of 2")
        self.assertContains(first_page, "?page=2")
        self.assertContains(second_page, "Page 2 of 2")
        self.assertContains(second_page, "?page=1")

    def test_list_uses_constant_queries_with_select_related_actors(self):
        for index in range(2):
            make_notification(
                self.recipient,
                self.actor,
                message=f"Notification small {index}",
            )

        with CaptureQueriesContext(connection) as small_queries:
            self.client.get(self.url)

        for index in range(6):
            make_notification(
                self.recipient,
                self.actor,
                message=f"Notification extra {index}",
            )

        with CaptureQueriesContext(connection) as large_queries:
            response = self.client.get(self.url)

        def notification_query_count(queries):
            return len(
                [
                    query
                    for query in queries.captured_queries
                    if "notifications_notification" in query["sql"]
                ]
            )

        self.assertEqual(response.status_code, 200)
        # Pagination count + row query + nav unread count, regardless of rows.
        self.assertEqual(notification_query_count(small_queries), 3)
        self.assertEqual(
            notification_query_count(large_queries),
            notification_query_count(small_queries),
        )


class MarkNotificationReadViewTests(TestCase):
    def setUp(self):
        self.recipient = make_user("ada")
        self.actor = make_user("grace")
        self.other = make_user("linus")
        self.notification = make_notification(self.recipient, self.actor)
        self.url = reverse(
            "notifications:mark_read", args=[self.notification.pk]
        )
        self.list_url = reverse("notifications:list")
        self.login_url = reverse("accounts:login")

    def test_anonymous_post_redirects_to_login(self):
        response = self.client.post(self.url)

        self.assertRedirects(response, f"{self.login_url}?next={self.url}")
        self.notification.refresh_from_db()
        self.assertFalse(self.notification.is_read)

    def test_recipient_post_marks_notification_read_and_redirects(self):
        self.client.force_login(self.recipient)

        response = self.client.post(self.url)

        self.assertRedirects(response, self.list_url)
        self.notification.refresh_from_db()
        self.assertTrue(self.notification.is_read)

    def test_non_recipient_gets_404_and_notification_stays_unread(self):
        self.client.force_login(self.other)

        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 404)
        self.notification.refresh_from_db()
        self.assertFalse(self.notification.is_read)

    def test_actor_who_is_not_recipient_gets_404(self):
        self.client.force_login(self.actor)

        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 404)
        self.notification.refresh_from_db()
        self.assertFalse(self.notification.is_read)

    def test_unknown_notification_returns_404(self):
        self.client.force_login(self.recipient)

        response = self.client.post(
            reverse("notifications:mark_read", args=[999999])
        )

        self.assertEqual(response.status_code, 404)

    def test_get_returns_405_and_leaves_notification_unread(self):
        self.client.force_login(self.recipient)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 405)
        self.notification.refresh_from_db()
        self.assertFalse(self.notification.is_read)


class MarkAllNotificationsReadViewTests(TestCase):
    def setUp(self):
        self.recipient = make_user("ada")
        self.actor = make_user("grace")
        self.other = make_user("linus")
        self.url = reverse("notifications:mark_all_read")
        self.list_url = reverse("notifications:list")
        self.login_url = reverse("accounts:login")

    def test_anonymous_post_redirects_to_login(self):
        make_notification(self.recipient, self.actor)

        response = self.client.post(self.url)

        self.assertRedirects(response, f"{self.login_url}?next={self.url}")
        self.assertEqual(Notification.objects.filter(is_read=False).count(), 1)

    def test_marks_only_current_users_unread_notifications_read(self):
        own_first = make_notification(self.recipient, self.actor)
        own_second = make_notification(self.recipient, self.other, verb="like")
        other_user = make_notification(self.other, self.actor)
        self.client.force_login(self.recipient)

        response = self.client.post(self.url)

        self.assertRedirects(response, self.list_url)
        for notification in (own_first, own_second):
            notification.refresh_from_db()
            self.assertTrue(notification.is_read)
        other_user.refresh_from_db()
        self.assertFalse(other_user.is_read)

    def test_post_with_nothing_unread_is_a_safe_no_op(self):
        self.client.force_login(self.recipient)

        response = self.client.post(self.url)

        self.assertRedirects(response, self.list_url)
        self.assertEqual(Notification.objects.count(), 0)

    def test_get_returns_405_and_does_not_mark_read(self):
        notification = make_notification(self.recipient, self.actor)
        self.client.force_login(self.recipient)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 405)
        notification.refresh_from_db()
        self.assertFalse(notification.is_read)


class NotificationNavBadgeTests(TestCase):
    def setUp(self):
        self.user = make_user("ada")
        self.actor = make_user("grace")
        self.other = make_user("linus")
        self.home_url = reverse("core:home")
        self.list_url = reverse("notifications:list")

    def test_anonymous_nav_has_no_notifications_link_or_count(self):
        response = self.client.get(self.home_url)

        self.assertNotContains(response, self.list_url)
        self.assertNotContains(response, "Notifications (")
        self.assertEqual(response.context["unread_notifications_count"], 0)

    def test_logged_in_with_zero_unread_shows_plain_link(self):
        make_notification(self.user, self.actor, is_read=True)
        make_notification(self.other, self.actor)
        self.client.force_login(self.user)

        response = self.client.get(self.home_url)

        self.assertContains(response, f'href="{self.list_url}"')
        self.assertContains(response, ">Notifications</a>")
        self.assertNotContains(response, "Notifications (0)")
        self.assertEqual(response.context["unread_notifications_count"], 0)

    def test_logged_in_with_unread_shows_count_in_nav(self):
        for _index in range(3):
            make_notification(self.user, self.actor)
        make_notification(self.other, self.actor)
        self.client.force_login(self.user)

        response = self.client.get(self.home_url)

        self.assertContains(response, "Notifications (3)")
        self.assertEqual(response.context["unread_notifications_count"], 3)

    def test_notifications_page_marks_link_active_and_counts_unread(self):
        make_notification(self.user, self.actor)
        self.client.force_login(self.user)

        response = self.client.get(self.list_url)

        self.assertContains(response, "Notifications (1)")
        self.assertContains(
            response,
            f'class="nav-link nav-notifications is-active" href="{self.list_url}" aria-current="page"',
        )

    def test_context_processor_runs_one_notification_count_query(self):
        for _index in range(4):
            make_notification(self.user, self.actor)
        self.client.force_login(self.user)

        with CaptureQueriesContext(connection) as queries:
            response = self.client.get(self.home_url)

        count_queries = [
            query["sql"]
            for query in queries.captured_queries
            if "notifications_notification" in query["sql"]
        ]
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(count_queries), 1)
        self.assertContains(response, "Notifications (4)")
