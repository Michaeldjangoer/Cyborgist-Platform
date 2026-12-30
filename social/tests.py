from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from notifications.models import Notification
from .models import Follow
from .services import (
    SelfFollowError,
    follow,
    followers_count,
    following_count,
    is_following,
    toggle_follow,
    unfollow,
)

User = get_user_model()


def make_user(username):
    """Create a user with an unusable password (tests use force_login)."""
    return User.objects.create_user(
        username=username, email=f"{username}@example.com"
    )


class FollowModelTests(TestCase):
    def setUp(self):
        self.ada = make_user("ada")
        self.grace = make_user("grace")

    def test_follow_can_be_created_and_has_readable_str(self):
        follow_row = Follow.objects.create(follower=self.ada, following=self.grace)

        self.assertEqual(str(follow_row), "ada follows grace")
        self.assertEqual(follow_row.follower, self.ada)
        self.assertEqual(follow_row.following, self.grace)
        self.assertIsNotNone(follow_row.created_at)

    def test_duplicate_follow_pair_is_rejected_by_database(self):
        Follow.objects.create(follower=self.ada, following=self.grace)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Follow.objects.create(follower=self.ada, following=self.grace)

        self.assertEqual(Follow.objects.count(), 1)

    def test_self_follow_is_rejected_by_database(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Follow.objects.create(follower=self.ada, following=self.ada)

        self.assertEqual(Follow.objects.count(), 0)

    def test_default_ordering_is_newest_first(self):
        linus = make_user("linus")
        first = Follow.objects.create(follower=self.ada, following=self.grace)
        second = Follow.objects.create(follower=self.ada, following=linus)
        base = timezone.now()
        Follow.objects.filter(pk=first.pk).update(
            created_at=base - timedelta(minutes=1)
        )
        Follow.objects.filter(pk=second.pk).update(created_at=base)

        self.assertEqual(
            list(Follow.objects.filter(follower=self.ada)),
            [second, first],
        )

    def test_related_names_expose_following_and_followers_sets(self):
        Follow.objects.create(follower=self.ada, following=self.grace)

        self.assertEqual(
            list(self.ada.following_set.values_list("following_id", flat=True)),
            [self.grace.pk],
        )
        self.assertEqual(
            list(self.grace.followers_set.values_list("follower_id", flat=True)),
            [self.ada.pk],
        )


class FollowServicesTests(TestCase):
    def setUp(self):
        self.ada = make_user("ada")
        self.grace = make_user("grace")
        self.linus = make_user("linus")

    def test_is_following_is_false_before_and_true_after_follow(self):
        self.assertFalse(is_following(self.ada, self.grace))

        follow(self.ada, self.grace)

        self.assertTrue(is_following(self.ada, self.grace))
        self.assertFalse(is_following(self.grace, self.ada))

    def test_follow_creates_once_and_is_idempotent(self):
        first = follow(self.ada, self.grace)
        second = follow(self.ada, self.grace)

        self.assertEqual(first.pk, second.pk)
        self.assertEqual(Follow.objects.count(), 1)

    def test_follow_rejects_self_follow(self):
        with self.assertRaises(SelfFollowError):
            follow(self.ada, self.ada)

        self.assertEqual(Follow.objects.count(), 0)

    def test_unfollow_deletes_and_is_idempotent(self):
        Follow.objects.create(follower=self.ada, following=self.grace)

        unfollow(self.ada, self.grace)
        unfollow(self.ada, self.grace)

        self.assertEqual(Follow.objects.count(), 0)

    def test_toggle_follow_returns_new_state_each_time(self):
        self.assertTrue(toggle_follow(self.ada, self.grace))
        self.assertTrue(is_following(self.ada, self.grace))
        self.assertEqual(Follow.objects.count(), 1)

        self.assertFalse(toggle_follow(self.ada, self.grace))
        self.assertFalse(is_following(self.ada, self.grace))
        self.assertEqual(Follow.objects.count(), 0)

        self.assertTrue(toggle_follow(self.ada, self.grace))
        self.assertEqual(Follow.objects.count(), 1)

    def test_toggle_follow_rejects_self_follow(self):
        with self.assertRaises(SelfFollowError):
            toggle_follow(self.ada, self.ada)

        self.assertEqual(Follow.objects.count(), 0)

    def test_counts_report_followers_and_following(self):
        follow(self.ada, self.grace)
        follow(self.linus, self.grace)
        follow(self.grace, self.ada)

        self.assertEqual(followers_count(self.grace), 2)
        self.assertEqual(following_count(self.grace), 1)
        self.assertEqual(followers_count(self.ada), 1)
        self.assertEqual(following_count(self.ada), 1)
        self.assertEqual(followers_count(self.linus), 0)
        self.assertEqual(following_count(self.linus), 1)

    def test_is_following_handles_missing_relationship_symmetrically(self):
        follow(self.ada, self.grace)

        self.assertTrue(is_following(self.ada, self.grace))
        self.assertFalse(is_following(self.ada, self.linus))
        self.assertFalse(is_following(self.linus, self.grace))


class FollowToggleViewTests(TestCase):
    def setUp(self):
        self.ada = make_user("ada")
        self.grace = make_user("grace")
        self.url = reverse("social:follow_toggle", args=["grace"])
        self.profile_url = reverse("accounts:profile_public", args=["grace"])

    def test_anonymous_post_redirects_to_login(self):
        response = self.client.post(self.url)

        self.assertRedirects(
            response, f"{reverse('accounts:login')}?next={self.url}"
        )
        self.assertEqual(Follow.objects.count(), 0)

    def test_logged_in_get_returns_405_and_does_not_follow(self):
        self.client.force_login(self.ada)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 405)
        self.assertEqual(Follow.objects.count(), 0)

    def test_unknown_username_returns_404(self):
        self.client.force_login(self.ada)

        response = self.client.post(
            reverse("social:follow_toggle", args=["does-not-exist"])
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(Follow.objects.count(), 0)

    def test_self_follow_redirects_back_with_message_and_no_row(self):
        self.client.force_login(self.ada)
        url = reverse("social:follow_toggle", args=["ada"])
        own_profile = reverse("accounts:profile_public", args=["ada"])

        response = self.client.post(
            url, {"next": own_profile}, follow=True
        )

        self.assertRedirects(response, own_profile)
        self.assertContains(response, "You cannot follow yourself.")
        self.assertEqual(Follow.objects.count(), 0)

    def test_valid_post_follows_and_redirects_to_next(self):
        self.client.force_login(self.ada)
        next_url = reverse("feed:list")

        response = self.client.post(
            self.url, {"next": next_url}, follow=True
        )

        self.assertRedirects(response, next_url)
        self.assertContains(response, "Followed grace.")
        self.assertTrue(
            Follow.objects.filter(
                follower=self.ada, following=self.grace
            ).exists()
        )

    def test_second_post_unfollows(self):
        self.client.force_login(self.ada)
        follow(self.ada, self.grace)

        response = self.client.post(
            self.url, {"next": self.profile_url}, follow=True
        )

        self.assertRedirects(response, self.profile_url)
        self.assertContains(response, "Unfollowed grace.")
        self.assertFalse(
            Follow.objects.filter(
                follower=self.ada, following=self.grace
            ).exists()
        )

    def test_http_referer_is_used_when_next_is_absent(self):
        self.client.force_login(self.ada)

        response = self.client.post(
            self.url, HTTP_REFERER="http://testserver/feed/"
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response["Location"], "http://testserver/feed/")
        self.assertEqual(Follow.objects.count(), 1)

    def test_unsafe_next_is_ignored_and_falls_back_to_target_profile(self):
        self.client.force_login(self.ada)

        response = self.client.post(
            self.url, {"next": "https://evil.example/redirect"}
        )

        self.assertRedirects(response, self.profile_url)
        self.assertEqual(Follow.objects.count(), 1)


class FollowListTests(TestCase):
    def setUp(self):
        self.ada = make_user("ada")
        self.grace = make_user("grace")
        self.linus = make_user("linus")
        self.followers_url = reverse("social:followers_list", args=["grace"])
        self.following_url = reverse("social:following_list", args=["grace"])

    def test_anonymous_followers_list_renders_members_with_links_and_avatars(self):
        follow(self.linus, self.grace)

        response = self.client.get(self.followers_url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "social/followers_list.html")
        self.assertContains(response, "linus")
        self.assertContains(response, "avatar avatar-small")
        self.assertContains(
            response, reverse("accounts:profile_public", args=["linus"])
        )
        self.assertContains(response, "1 follower")
        self.assertContains(response, "0 following")
        self.assertNotContains(response, 'class="follow-form')
        self.assertNotContains(response, ">ada</a>")

    def test_anonymous_following_list_renders_correct_members(self):
        follow(self.grace, self.linus)

        response = self.client.get(self.following_url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "social/following_list.html")
        self.assertContains(response, "avatar avatar-small")
        self.assertContains(
            response, reverse("accounts:profile_public", args=["linus"])
        )
        self.assertNotContains(
            response, reverse("accounts:profile_public", args=["ada"])
        )
        self.assertContains(response, "0 followers")
        self.assertContains(response, "1 following")
        self.assertNotContains(response, 'class="follow-form')

    def test_unknown_username_returns_404_for_both_lists(self):
        self.assertEqual(
            self.client.get(
                reverse("social:followers_list", args=["nobody"])
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(
                reverse("social:following_list", args=["nobody"])
            ).status_code,
            404,
        )

    def test_followers_list_is_paginated_twenty_per_page(self):
        base = timezone.now()
        for index in range(25):
            member = make_user(f"follower{index:02d}")
            row = Follow.objects.create(follower=member, following=self.grace)
            Follow.objects.filter(pk=row.pk).update(
                created_at=base - timedelta(minutes=index)
            )

        page_one = self.client.get(self.followers_url)
        page_two = self.client.get(f"{self.followers_url}?page=2")
        page_three = self.client.get(f"{self.followers_url}?page=3")

        self.assertEqual(len(page_one.context["follows"]), 20)
        self.assertEqual(len(page_two.context["follows"]), 5)
        self.assertContains(page_two, "Page 2 of 2")
        self.assertContains(page_two, "follower24")
        self.assertEqual(page_three.status_code, 404)

    def test_empty_states_for_both_lists(self):
        followers_response = self.client.get(self.followers_url)
        following_response = self.client.get(self.following_url)

        self.assertContains(followers_response, "No followers yet.")
        self.assertContains(following_response, "Not following anyone yet.")

    def test_logged_in_viewer_sees_follow_buttons_for_other_members(self):
        katherine = make_user("katherine")
        follow(self.ada, self.grace)
        follow(self.linus, self.grace)
        follow(katherine, self.grace)
        follow(self.ada, self.linus)
        follow(self.grace, self.ada)
        follow(self.grace, self.linus)
        self.client.force_login(self.ada)

        followers_response = self.client.get(self.followers_url)

        # ada is the viewer and a follower of grace, so her own row has no button.
        self.assertNotContains(
            followers_response,
            f'action="{reverse("social:follow_toggle", args=["ada"])}"',
        )
        self.assertContains(
            followers_response,
            f'action="{reverse("social:follow_toggle", args=["linus"])}"',
        )
        self.assertContains(followers_response, 'aria-label="Unfollow linus"')
        self.assertContains(
            followers_response,
            f'action="{reverse("social:follow_toggle", args=["katherine"])}"',
        )
        self.assertContains(followers_response, 'aria-label="Follow katherine"')

        # On grace's following list ada is the viewer, and linus is followed.
        following_response = self.client.get(self.following_url)
        self.assertNotContains(
            following_response,
            f'action="{reverse("social:follow_toggle", args=["ada"])}"',
        )
        self.assertContains(
            following_response,
            f'action="{reverse("social:follow_toggle", args=["linus"])}"',
        )
        self.assertContains(following_response, 'aria-label="Unfollow linus"')


class FollowNotificationWiringTests(TestCase):
    def setUp(self):
        self.follower = make_user("ada")
        self.followed = make_user("grace")
        self.other = make_user("linus")

    def test_follow_creates_notification_for_followed_user(self):
        follow(self.follower, self.followed)

        notification = Notification.objects.get()
        self.assertEqual(notification.recipient, self.followed)
        self.assertEqual(notification.actor, self.follower)
        self.assertEqual(notification.verb, "follow")
        self.assertEqual(notification.target_url, "/accounts/u/ada/")
        self.assertEqual(notification.message, "ada followed you")
        self.assertFalse(notification.is_read)

    def test_repeat_follow_is_idempotent_and_creates_no_duplicate(self):
        follow(self.follower, self.followed)
        follow(self.follower, self.followed)

        self.assertEqual(Follow.objects.count(), 1)
        self.assertEqual(Notification.objects.count(), 1)

    def test_self_follow_creates_no_notification(self):
        with self.assertRaises(SelfFollowError):
            follow(self.follower, self.follower)

        self.assertEqual(Follow.objects.count(), 0)
        self.assertEqual(Notification.objects.count(), 0)

    def test_unfollow_neither_creates_nor_deletes_notifications(self):
        follow(self.follower, self.followed)
        notification = Notification.objects.get()

        unfollow(self.follower, self.followed)

        self.assertEqual(Follow.objects.count(), 0)
        self.assertEqual(Notification.objects.count(), 1)
        self.assertEqual(Notification.objects.get(), notification)

    def test_toggle_follow_creates_notification_only_when_following(self):
        self.assertTrue(toggle_follow(self.follower, self.followed))
        self.assertEqual(Notification.objects.count(), 1)

        self.assertFalse(toggle_follow(self.follower, self.followed))
        self.assertEqual(Notification.objects.count(), 1)

        self.assertTrue(toggle_follow(self.follower, self.followed))
        self.assertEqual(Notification.objects.filter(verb="follow").count(), 2)

    def test_follow_toggle_view_creates_notification_for_target(self):
        self.client.force_login(self.follower)

        response = self.client.post(
            reverse("social:follow_toggle", args=[self.followed.username])
        )

        self.assertEqual(response.status_code, 302)
        notification = Notification.objects.get()
        self.assertEqual(notification.recipient, self.followed)
        self.assertEqual(notification.actor, self.follower)
        self.assertEqual(notification.verb, "follow")

    def test_unfollow_toggle_view_does_not_remove_existing_notification(self):
        follow(self.follower, self.followed)
        self.client.force_login(self.follower)

        response = self.client.post(
            reverse("social:follow_toggle", args=[self.followed.username])
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(Notification.objects.count(), 1)
