import os
import shutil
import tempfile
from datetime import timedelta
from io import BytesIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, connection, transaction
from django.db.models import Count
from django.test import SimpleTestCase, TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from notifications.models import Notification
from social.models import Follow

from .constants import (
    FORBIDDEN_CONTENT_ERROR,
    POST_CATEGORIES,
    contains_forbidden_content,
)
from .forms import (
    IMAGE_TOO_LARGE_ERROR,
    MAX_IMAGE_SIZE_BYTES,
    CommentForm,
)
from .models import Comment, CommentLike, Like, Post

User = get_user_model()


def make_user(username, **extra):
    """Create a user with an unusable password (tests use force_login)."""
    data = {"username": username, "email": f"{username}@example.com"}
    data.update(extra)
    return User.objects.create_user(**data)


def make_post(author, **extra):
    data = {"author": author, "body": "A short post about science."}
    data.update(extra)
    return Post.objects.create(**data)


def make_comment(post, author, **extra):
    data = {"post": post, "author": author, "body": "A thoughtful comment."}
    data.update(extra)
    return Comment.objects.create(**data)


def make_png(name="tiny.png"):
    buffer = BytesIO()
    Image.new("RGB", (4, 4), (15, 107, 92)).save(buffer, format="PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


def make_oversized_png(name="huge.png"):
    buffer = BytesIO()
    Image.new("RGB", (4, 4), (15, 107, 92)).save(buffer, format="PNG")
    data = buffer.getvalue() + b"\0" * (MAX_IMAGE_SIZE_BYTES + 1)
    return SimpleUploadedFile(name, data, content_type="image/png")


class FeedConstantsTests(SimpleTestCase):
    def test_categories_are_exactly_the_allowed_topics_plus_general(self):
        self.assertEqual(
            POST_CATEGORIES,
            [
                ("art", "Art"),
                ("science", "Science"),
                ("technology", "Technology"),
                ("sports", "Sports"),
                ("philosophy", "Philosophy"),
                ("personal_development", "Personal Development"),
                ("general", "General"),
            ],
        )

    def test_forbidden_content_detection_flags_adult_terms(self):
        for sample in (
            "Check out this porn link",
            "PORN",
            "A nude photo",
            "This is about nudity",
            "adult   content inside",
            "Join my OnlyFans",
            "Some sexually explicit text",
        ):
            with self.subTest(sample=sample):
                self.assertTrue(contains_forbidden_content(sample))

    def test_forbidden_content_detection_allows_ordinary_text(self):
        for sample in (
            "A lesson on art, science, and philosophy.",
            "The history of Sussex.",
            "An essay about technology and society.",
            "",
        ):
            with self.subTest(sample=sample):
                self.assertFalse(contains_forbidden_content(sample))


class PostModelTests(TestCase):
    def setUp(self):
        self.user = make_user("ada")
        self.other = make_user("grace")

    def test_default_category_is_general(self):
        post = make_post(self.user)

        self.assertEqual(post.category, "general")
        self.assertEqual(post.get_category_display(), "General")

    def test_str_contains_body_preview_and_author(self):
        body = "x" * 45 + " trailing words"
        post = make_post(self.user, body=body)

        self.assertIn(body[:40], str(post))
        self.assertIn("ada", str(post))

    def test_default_ordering_is_newest_first(self):
        first = make_post(self.user, body="Older post")
        second = make_post(self.user, body="Newer post")
        now = timezone.now()
        Post.objects.filter(pk=first.pk).update(created_at=now - timedelta(minutes=5))
        Post.objects.filter(pk=second.pk).update(created_at=now)

        self.assertEqual(list(Post.objects.all()), [second, first])

    def test_invalid_category_is_rejected_by_full_clean(self):
        post = Post(author=self.user, body="A political topic.", category="politics")

        with self.assertRaises(ValidationError):
            post.full_clean()

    def test_like_count_property_counts_likes(self):
        post = make_post(self.user)
        Like.objects.create(post=post, user=self.user)
        Like.objects.create(post=post, user=self.other)

        self.assertEqual(post.like_count, 2)

    def test_annotated_like_count_needs_no_extra_query(self):
        post = make_post(self.user)
        Like.objects.create(post=post, user=self.other)

        annotated = Post.objects.annotate(like_count=Count("likes")).get(pk=post.pk)
        with self.assertNumQueries(0):
            self.assertEqual(annotated.like_count, 1)

    def test_duplicate_like_is_rejected_by_constraint(self):
        post = make_post(self.user)
        Like.objects.create(post=post, user=self.user)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Like.objects.create(post=post, user=self.user)

        self.assertEqual(Like.objects.filter(post=post, user=self.user).count(), 1)

    def test_likes_cascade_when_post_is_deleted(self):
        post = make_post(self.user)
        Like.objects.create(post=post, user=self.other)

        post.delete()

        self.assertEqual(Like.objects.count(), 0)

    def test_posts_cascade_when_author_is_deleted(self):
        make_post(self.user)

        self.user.delete()

        self.assertEqual(Post.objects.count(), 0)

    def test_image_field_is_optional_with_dated_upload_path(self):
        field = Post._meta.get_field("image")

        self.assertEqual(field.upload_to, "posts/%Y/%m/")
        self.assertTrue(field.blank)
        self.assertTrue(field.null)


class FeedListTests(TestCase):
    def setUp(self):
        self.author = make_user("ada")
        self.other = make_user("grace")
        self.url = reverse("feed:list")

    def test_empty_feed_renders_empty_state(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "feed/feed_list.html")
        self.assertContains(response, "No posts yet. Be the first to post.")
        self.assertNotContains(response, reverse("feed:create"))
        self.assertNotContains(response, "New post")

    def test_logged_in_empty_feed_shows_new_post_button(self):
        self.client.force_login(self.author)

        response = self.client.get(self.url)

        self.assertContains(response, f'href="{reverse("feed:create")}"')
        self.assertContains(response, "New post")

    def test_logged_in_feed_shows_new_post_button_with_posts(self):
        make_post(self.author)
        self.client.force_login(self.author)

        response = self.client.get(self.url)

        self.assertContains(response, f'href="{reverse("feed:create")}"')

    def test_anonymous_feed_has_no_new_post_button_with_posts(self):
        make_post(self.author)

        response = self.client.get(self.url)

        self.assertNotContains(response, f'href="{reverse("feed:create")}"')

    def test_feed_shows_newest_first_with_author_category_and_likes(self):
        older = make_post(self.author, body="Older art note", category="art")
        newer = make_post(
            self.author, body="Newer science idea", category="science"
        )
        now = timezone.now()
        Post.objects.filter(pk=older.pk).update(created_at=now - timedelta(hours=2))
        Post.objects.filter(pk=newer.pk).update(created_at=now)
        Like.objects.create(post=newer, user=self.other)

        response = self.client.get(self.url)
        html = response.content.decode()

        self.assertLess(html.index("Newer science idea"), html.index("Older art note"))
        self.assertContains(
            response, reverse("accounts:profile_public", args=[self.author.username])
        )
        self.assertContains(response, "ada")
        self.assertContains(response, "Science")
        self.assertContains(response, "Art")
        self.assertContains(response, "1 like")
        self.assertContains(response, f'action="{reverse("feed:like_toggle", args=[newer.pk])}"')
        self.assertContains(response, "<time")
        self.assertContains(response, "View post")

    def test_feed_is_paginated_twenty_per_page(self):
        base = timezone.now()
        for index in range(25):
            post = make_post(self.author, body=f"Pagination post {index:02d}")
            Post.objects.filter(pk=post.pk).update(
                created_at=base - timedelta(minutes=index)
            )

        page_one = self.client.get(self.url)
        page_two = self.client.get(f"{self.url}?page=2")
        page_three = self.client.get(f"{self.url}?page=3")

        self.assertEqual(len(page_one.context["posts"]), 20)
        self.assertTrue(page_one.context["page_obj"].has_next())
        self.assertContains(page_one, "Pagination post 00")
        self.assertNotContains(page_one, "Pagination post 24")
        self.assertEqual(len(page_two.context["posts"]), 5)
        self.assertContains(page_two, "Pagination post 24")
        self.assertContains(page_two, "Page 2 of 2")
        self.assertEqual(page_three.status_code, 404)

    def test_feed_list_query_count_does_not_grow_with_authors(self):
        for index in range(8):
            user = make_user(f"writer{index}")
            post = make_post(user, body=f"Post by writer {index}")
            Like.objects.create(post=post, user=self.other)

        with CaptureQueriesContext(connection) as queries:
            response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertLessEqual(len(queries), 4)

    def test_logged_in_feed_marks_liked_posts(self):
        post = make_post(self.author)
        Like.objects.create(post=post, user=self.other)
        self.client.force_login(self.other)

        response = self.client.get(self.url)

        self.assertEqual(response.context["liked_post_ids"], {post.pk})
        self.assertContains(response, ">Unlike</button>")


class PostDetailTests(TestCase):
    def setUp(self):
        self.author = make_user("ada")
        self.other = make_user("grace")
        self.post = make_post(
            self.author, body="A post about circuits and art.", category="technology"
        )
        self.url = reverse("feed:detail", args=[self.post.pk])

    def test_existing_post_detail_renders_full_post(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "feed/feed_detail.html")
        self.assertContains(response, "A post about circuits and art.")
        self.assertContains(
            response, reverse("accounts:profile_public", args=[self.author.username])
        )
        self.assertContains(response, "Technology")
        self.assertContains(response, "0 likes")
        self.assertContains(response, f'href="{reverse("feed:list")}"')

    def test_missing_post_detail_returns_404(self):
        response = self.client.get(reverse("feed:detail", args=[999999]))

        self.assertEqual(response.status_code, 404)

    def test_delete_control_only_shown_to_author(self):
        delete_url = reverse("feed:delete", args=[self.post.pk])

        anon_response = self.client.get(self.url)
        self.assertNotContains(anon_response, f'action="{delete_url}"')

        self.client.force_login(self.other)
        other_response = self.client.get(self.url)
        self.assertNotContains(other_response, f'action="{delete_url}"')

        self.client.force_login(self.author)
        author_response = self.client.get(self.url)
        self.assertContains(author_response, f'action="{delete_url}"')
        self.assertContains(author_response, "Delete post")

    def test_detail_shows_unlike_for_a_post_the_user_liked(self):
        Like.objects.create(post=self.post, user=self.author)
        self.client.force_login(self.author)

        response = self.client.get(self.url)

        self.assertEqual(response.context["liked_post_ids"], {self.post.pk})
        self.assertContains(response, ">Unlike</button>")
        self.assertContains(response, "1 like")

    def test_detail_shows_like_for_a_post_the_user_has_not_liked(self):
        self.client.force_login(self.other)

        response = self.client.get(self.url)

        self.assertEqual(response.context["liked_post_ids"], set())
        self.assertContains(response, ">Like</button>")
        self.assertNotContains(response, ">Unlike</button>")


class PostCreateTests(TestCase):
    def setUp(self):
        self.author = make_user("ada")
        self.other = make_user("grace")
        self.url = reverse("feed:create")
        self.login_url = reverse("accounts:login")

    def test_create_requires_login_on_get(self):
        response = self.client.get(self.url)

        self.assertRedirects(response, f"{self.login_url}?next={self.url}")

    def test_create_requires_login_on_post(self):
        response = self.client.post(self.url, {"body": "Not logged in."})

        self.assertRedirects(response, f"{self.login_url}?next={self.url}")
        self.assertEqual(Post.objects.count(), 0)

    def test_create_page_renders_fields_and_rule_reminder(self):
        self.client.force_login(self.author)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "feed/feed_create.html")
        self.assertContains(
            response,
            "No adult/sexual/nude content. Topics: Art, Science, Technology, "
            "Sports, Philosophy, Personal Development.",
        )
        for field in ("body", "category", "image"):
            self.assertContains(response, f'name="{field}"')
        self.assertContains(response, 'enctype="multipart/form-data"')
        self.assertContains(
            response, "Adult/sexual/nude imagery is forbidden and will be removed."
        )

    def test_valid_post_creates_post_and_redirects_to_detail(self):
        self.client.force_login(self.author)

        response = self.client.post(
            self.url,
            {"body": "  A thoughtful post about circuits.  ", "category": "technology"},
            follow=True,
        )

        post = Post.objects.get()
        self.assertRedirects(response, reverse("feed:detail", args=[post.pk]))
        self.assertEqual(post.author, self.author)
        self.assertEqual(post.body, "A thoughtful post about circuits.")
        self.assertEqual(post.category, "technology")
        self.assertFalse(bool(post.image))
        self.assertContains(response, "Post created.")
        self.assertContains(response, "A thoughtful post about circuits.")

    def test_omitted_category_falls_back_to_general(self):
        self.client.force_login(self.author)

        response = self.client.post(self.url, {"body": "A general thought."})

        post = Post.objects.get()
        self.assertRedirects(response, reverse("feed:detail", args=[post.pk]))
        self.assertEqual(post.category, "general")

    def test_invalid_category_is_rejected(self):
        self.client.force_login(self.author)

        response = self.client.post(
            self.url, {"body": "A post with a bad topic.", "category": "politics"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("category", response.context["form"].errors)
        self.assertEqual(Post.objects.count(), 0)

    def test_banned_word_content_is_rejected(self):
        self.client.force_login(self.author)

        response = self.client.post(
            self.url, {"body": "This is porn content.", "category": "general"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["form"].errors["body"], [FORBIDDEN_CONTENT_ERROR]
        )
        self.assertEqual(Post.objects.count(), 0)

    def test_banned_phrase_is_rejected_case_insensitively(self):
        self.client.force_login(self.author)

        response = self.client.post(
            self.url, {"body": "Selling ADULT CONTENT here.", "category": "general"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["form"].errors["body"], [FORBIDDEN_CONTENT_ERROR]
        )
        self.assertEqual(Post.objects.count(), 0)

    def test_body_longer_than_one_thousand_characters_is_rejected(self):
        self.client.force_login(self.author)

        response = self.client.post(self.url, {"body": "x" * 1001})

        self.assertEqual(response.status_code, 200)
        self.assertIn("body", response.context["form"].errors)
        self.assertEqual(Post.objects.count(), 0)

    def test_body_of_exactly_one_thousand_characters_is_accepted(self):
        self.client.force_login(self.author)

        response = self.client.post(self.url, {"body": "x" * 1000})

        self.assertEqual(response.status_code, 302)
        self.assertEqual(Post.objects.count(), 1)

    def test_blank_body_is_rejected(self):
        self.client.force_login(self.author)

        response = self.client.post(self.url, {"body": "   ", "category": "art"})

        self.assertEqual(response.status_code, 200)
        self.assertIn("body", response.context["form"].errors)
        self.assertEqual(Post.objects.count(), 0)

    def test_author_cannot_be_spoofed_in_form_data(self):
        self.client.force_login(self.author)

        response = self.client.post(
            self.url,
            {"body": "Legitimate post.", "category": "science", "author": self.other.pk},
        )

        post = Post.objects.get()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(post.author, self.author)

    def test_non_image_upload_is_rejected(self):
        self.client.force_login(self.author)
        upload = SimpleUploadedFile(
            "notes.txt", b"this is not an image", content_type="text/plain"
        )

        response = self.client.post(
            self.url, {"body": "With a bad file.", "category": "art", "image": upload}
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("image", response.context["form"].errors)
        self.assertEqual(Post.objects.count(), 0)


class ImageUploadTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls._temp_media = tempfile.mkdtemp(prefix="cyborgist-test-media-")
        cls._media_override = override_settings(MEDIA_ROOT=cls._temp_media)
        cls._media_override.enable()

    @classmethod
    def tearDownClass(cls):
        cls._media_override.disable()
        shutil.rmtree(cls._temp_media, ignore_errors=True)
        super().tearDownClass()

    def setUp(self):
        self.author = make_user("ada")
        self.url = reverse("feed:create")
        self.client.force_login(self.author)

    def test_uploading_png_via_create_form_saves_image_and_shows_it(self):
        response = self.client.post(
            self.url,
            {
                "body": "A post with an image.",
                "category": "art",
                "image": make_png("art.png"),
            },
        )

        post = Post.objects.get()
        self.assertRedirects(response, reverse("feed:detail", args=[post.pk]))
        self.assertTrue(post.image.name.startswith("posts/"))
        self.assertRegex(post.image.name, r"^posts/\d{4}/\d{2}/art")
        self.assertTrue(post.image.name.endswith(".png"))
        self.assertTrue(post.image.storage.exists(post.image.name))
        self.assertEqual(post.image.url, f"/media/{post.image.name}")

        detail = self.client.get(reverse("feed:detail", args=[post.pk]))
        self.assertContains(detail, post.image.url)
        self.assertContains(detail, f'src="/media/{post.image.name}"')
        self.assertContains(detail, "<img")

        self.client.logout()
        feed = self.client.get(reverse("feed:list"))
        self.assertContains(feed, post.image.url)

    def _media_files(self):
        found = set()
        for root, _dirs, files in os.walk(self._temp_media):
            for name in files:
                found.add(os.path.relpath(os.path.join(root, name), self._temp_media))
        return found

    def test_upload_with_forbidden_body_does_not_save_post_or_file(self):
        before = self._media_files()

        response = self.client.post(
            self.url,
            {
                "body": "Some nude content",
                "category": "art",
                "image": make_png("blocked.png"),
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("body", response.context["form"].errors)
        self.assertEqual(Post.objects.count(), 0)
        self.assertEqual(self._media_files(), before)

    def test_uploaded_image_larger_than_five_megabytes_is_rejected(self):
        before = self._media_files()

        response = self.client.post(
            self.url,
            {
                "body": "A post with an oversized image.",
                "category": "art",
                "image": make_oversized_png("huge.png"),
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["form"].errors["image"], [IMAGE_TOO_LARGE_ERROR]
        )
        self.assertEqual(Post.objects.count(), 0)
        self.assertEqual(self._media_files(), before)


class PostDeleteTests(TestCase):
    def setUp(self):
        self.author = make_user("ada")
        self.other = make_user("grace")
        self.post = make_post(self.author)
        self.url = reverse("feed:delete", args=[self.post.pk])
        self.login_url = reverse("accounts:login")

    def test_anonymous_post_redirects_to_login(self):
        response = self.client.post(self.url)

        self.assertRedirects(response, f"{self.login_url}?next={self.url}")
        self.assertTrue(Post.objects.filter(pk=self.post.pk).exists())

    def test_anonymous_get_redirects_to_login(self):
        response = self.client.get(self.url)

        self.assertRedirects(response, f"{self.login_url}?next={self.url}")
        self.assertTrue(Post.objects.filter(pk=self.post.pk).exists())

    def test_non_author_post_is_forbidden(self):
        self.client.force_login(self.other)

        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 403)
        self.assertTrue(Post.objects.filter(pk=self.post.pk).exists())

    def test_get_is_not_allowed_even_for_author(self):
        self.client.force_login(self.author)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 405)
        self.assertTrue(Post.objects.filter(pk=self.post.pk).exists())

    def test_author_post_deletes_post_and_redirects_to_feed(self):
        self.client.force_login(self.author)

        response = self.client.post(self.url, follow=True)

        self.assertRedirects(response, reverse("feed:list"))
        self.assertFalse(Post.objects.filter(pk=self.post.pk).exists())
        self.assertContains(response, "Post deleted.")

    def test_deleting_unknown_post_returns_404(self):
        self.client.force_login(self.author)

        response = self.client.post(reverse("feed:delete", args=[999999]))

        self.assertEqual(response.status_code, 404)


class LikeToggleTests(TestCase):
    def setUp(self):
        self.author = make_user("ada")
        self.other = make_user("grace")
        self.post = make_post(self.author)
        self.url = reverse("feed:like_toggle", args=[self.post.pk])
        self.detail_url = reverse("feed:detail", args=[self.post.pk])
        self.login_url = reverse("accounts:login")

    def test_anonymous_post_redirects_to_login(self):
        response = self.client.post(self.url)

        self.assertRedirects(response, f"{self.login_url}?next={self.url}")
        self.assertEqual(Like.objects.count(), 0)

    def test_get_is_not_allowed_for_logged_in_users(self):
        self.client.force_login(self.other)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 405)
        self.assertEqual(Like.objects.count(), 0)

    def test_first_post_likes_post_and_redirects_to_next(self):
        self.client.force_login(self.other)

        response = self.client.post(self.url, {"next": self.detail_url})

        self.assertRedirects(response, self.detail_url)
        like = Like.objects.get()
        self.assertEqual(like.post, self.post)
        self.assertEqual(like.user, self.other)
        detail = self.client.get(self.detail_url)
        self.assertContains(detail, "1 like")
        self.assertContains(detail, ">Unlike</button>")

    def test_second_post_unlikes_post(self):
        self.client.force_login(self.other)

        first = self.client.post(self.url, {"next": self.detail_url})
        second = self.client.post(self.url, {"next": self.detail_url})

        self.assertRedirects(first, self.detail_url)
        self.assertRedirects(second, self.detail_url)
        self.assertEqual(Like.objects.count(), 0)
        detail = self.client.get(self.detail_url)
        self.assertContains(detail, "0 likes")
        self.assertContains(detail, ">Like</button>")

    def test_two_users_create_two_unique_likes(self):
        self.client.force_login(self.other)
        self.client.post(self.url, {"next": self.detail_url})
        self.client.force_login(self.author)
        self.client.post(self.url, {"next": self.detail_url})

        self.assertEqual(Like.objects.filter(post=self.post).count(), 2)
        self.assertEqual(
            Like.objects.filter(post=self.post, user=self.other).count(), 1
        )
        self.assertEqual(
            Like.objects.filter(post=self.post, user=self.author).count(), 1
        )
        annotated = Post.objects.annotate(like_count=Count("likes")).get(
            pk=self.post.pk
        )
        self.assertEqual(annotated.like_count, 2)

    def test_referer_is_used_when_next_is_absent(self):
        self.client.force_login(self.other)

        response = self.client.post(self.url, HTTP_REFERER=self.detail_url)

        self.assertRedirects(response, self.detail_url)
        self.assertEqual(Like.objects.count(), 1)

    def test_next_query_parameter_is_supported(self):
        self.client.force_login(self.other)

        response = self.client.post(f"{self.url}?next={self.detail_url}")

        self.assertRedirects(response, self.detail_url)
        self.assertEqual(Like.objects.count(), 1)

    def test_external_next_is_ignored_and_falls_back_to_feed(self):
        self.client.force_login(self.other)

        response = self.client.post(
            self.url, {"next": "https://evil.example/phish"}
        )

        self.assertRedirects(response, reverse("feed:list"))
        self.assertEqual(Like.objects.count(), 1)

    def test_liking_unknown_post_returns_404(self):
        self.client.force_login(self.other)

        response = self.client.post(reverse("feed:like_toggle", args=[999999]))

        self.assertEqual(response.status_code, 404)
        self.assertEqual(Like.objects.count(), 0)

    def test_like_create_race_is_treated_as_already_liked(self):
        self.client.force_login(self.other)
        Like.objects.create(post=self.post, user=self.other)

        class NoExistingLike:
            def first(self):
                return None

        # Simulate a concurrent request inserting the like after the view's
        # initial lookup but before its create call.
        with patch(
            "feed.views.Like.objects.filter", return_value=NoExistingLike()
        ):
            response = self.client.post(self.url, {"next": self.detail_url})

        self.assertRedirects(response, self.detail_url)
        self.assertEqual(
            Like.objects.filter(post=self.post, user=self.other).count(), 1
        )
        self.assertEqual(Like.objects.filter(post=self.post).count(), 1)


class FeedNavigationTests(TestCase):
    def setUp(self):
        self.user = make_user("ada")

    def test_navigation_has_feed_link_for_anonymous_users(self):
        response = self.client.get(reverse("core:home"))

        self.assertContains(response, f'href="{reverse("feed:list")}"')
        self.assertContains(response, ">Feed</a>")

    def test_navigation_has_feed_link_for_logged_in_users(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("core:home"))

        self.assertContains(response, f'href="{reverse("feed:list")}"')
        self.assertContains(response, ">Feed</a>")

    def test_feed_nav_link_is_marked_active_on_feed_pages(self):
        response = self.client.get(reverse("feed:list"))

        self.assertContains(
            response,
            f'class="nav-link is-active" href="{reverse("feed:list")}"',
        )

    def test_legacy_placeholder_url_name_resolves_to_feed_list(self):
        self.assertEqual(reverse("feed:placeholder"), reverse("feed:list"))

        response = self.client.get(reverse("feed:placeholder"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "feed/feed_list.html")


class FollowingFeedTests(TestCase):
    def setUp(self):
        self.viewer = make_user("ada")
        self.followed = make_user("grace")
        self.unfollowed = make_user("linus")
        self.url = reverse("feed:following")
        Follow.objects.create(follower=self.viewer, following=self.followed)

    def test_anonymous_redirects_to_login(self):
        response = self.client.get(self.url)

        self.assertRedirects(
            response, f"{reverse('accounts:login')}?next={self.url}"
        )

    def test_shows_only_followed_users_posts_newest_first(self):
        older = make_post(self.followed, body="Older followed post")
        base = timezone.now()
        Post.objects.filter(pk=older.pk).update(
            created_at=base - timedelta(minutes=10)
        )
        newer = make_post(self.followed, body="Newer followed post")
        Post.objects.filter(pk=newer.pk).update(created_at=base)
        make_post(self.viewer, body="Own post should not appear")
        make_post(self.unfollowed, body="Unfollowed post should not appear")
        self.client.force_login(self.viewer)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "feed/feed_following.html")
        self.assertTemplateUsed(response, "feed/_post_card.html")
        html = response.content.decode()
        self.assertIn("Newer followed post", html)
        self.assertIn("Older followed post", html)
        self.assertLess(
            html.index("Newer followed post"), html.index("Older followed post")
        )
        self.assertNotContains(response, "Own post should not appear")
        self.assertNotContains(response, "Unfollowed post should not appear")
        self.assertContains(response, "View post")
        self.assertContains(
            response,
            reverse("accounts:profile_public", args=[self.followed.username]),
        )

    def test_empty_state_when_following_nobody_links_to_feed(self):
        Follow.objects.all().delete()
        self.client.force_login(self.viewer)

        response = self.client.get(self.url)

        self.assertContains(
            response, "You're not following anyone yet. Find people to follow."
        )
        self.assertContains(
            response,
            f'class="button button-primary" href="{reverse("feed:list")}">Browse the feed</a>',
        )

    def test_empty_state_when_followed_members_have_no_posts(self):
        self.client.force_login(self.viewer)

        response = self.client.get(self.url)

        self.assertContains(response, "No posts from people you follow yet.")
        self.assertContains(response, f'href="{reverse("feed:list")}"')

    def test_following_feed_is_paginated_twenty_per_page(self):
        base = timezone.now()
        for index in range(25):
            post = make_post(self.followed, body=f"Following post {index:02d}")
            Post.objects.filter(pk=post.pk).update(
                created_at=base - timedelta(minutes=index)
            )
        self.client.force_login(self.viewer)

        page_one = self.client.get(self.url)
        page_two = self.client.get(f"{self.url}?page=2")
        page_three = self.client.get(f"{self.url}?page=3")

        self.assertEqual(len(page_one.context["posts"]), 20)
        self.assertEqual(len(page_two.context["posts"]), 5)
        self.assertContains(page_two, "Following post 24")
        self.assertContains(page_two, "Page 2 of 2")
        self.assertEqual(page_three.status_code, 404)

    def test_query_count_does_not_grow_with_followed_authors(self):
        def add_author(index, label):
            author = make_user(label)
            Follow.objects.create(follower=self.viewer, following=author)
            make_post(author, body=f"Post by {label}")
            return index

        add_author(0, "writer0")
        add_author(1, "writer1")
        self.client.force_login(self.viewer)

        with CaptureQueriesContext(connection) as baseline:
            response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "author", response.context["posts"].query.select_related
        )

        for index in range(2, 8):
            add_author(index, f"writer{index}")

        with CaptureQueriesContext(connection) as expanded:
            response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(expanded), len(baseline))
        self.assertLessEqual(len(expanded), 10)


class FeedTabTests(TestCase):
    def setUp(self):
        self.user = make_user("ada")
        self.feed_url = reverse("feed:list")
        self.following_url = reverse("feed:following")

    def test_anonymous_feed_shows_all_tab_without_following_tab(self):
        response = self.client.get(self.feed_url)

        self.assertContains(
            response,
            f'class="feed-tab is-active" href="{self.feed_url}" aria-current="page">All</a>',
        )
        self.assertNotContains(response, self.following_url)
        self.assertNotContains(response, ">Following</a>")

    def test_logged_in_tabs_are_visible_with_correct_active_state(self):
        self.client.force_login(self.user)

        feed_response = self.client.get(self.feed_url)

        self.assertContains(
            feed_response,
            f'class="feed-tab is-active" href="{self.feed_url}" aria-current="page">All</a>',
        )
        self.assertContains(
            feed_response,
            f'class="feed-tab" href="{self.following_url}">Following</a>',
        )

        following_response = self.client.get(self.following_url)

        self.assertContains(
            following_response,
            f'class="feed-tab is-active" href="{self.following_url}" aria-current="page">Following</a>',
        )
        self.assertContains(
            following_response,
            f'class="feed-tab" href="{self.feed_url}">All</a>',
        )
        self.assertContains(
            following_response,
            f'class="nav-link is-active" href="{self.feed_url}" aria-current="page">Feed</a>',
        )


class CommentModelTests(TestCase):
    def setUp(self):
        self.author = make_user("ada")
        self.commenter = make_user("grace")
        self.post = make_post(self.author)

    def test_comment_can_be_created_and_links_post_and_author(self):
        comment = make_comment(self.post, self.commenter, body="Nice post.")

        self.assertEqual(comment.post, self.post)
        self.assertEqual(comment.author, self.commenter)
        self.assertEqual(comment.body, "Nice post.")
        self.assertIsNotNone(comment.created_at)
        self.assertIsNotNone(comment.updated_at)
        self.assertEqual(list(self.post.comments.all()), [comment])
        self.assertEqual(list(self.commenter.comments.all()), [comment])

    def test_default_ordering_is_oldest_first_then_id(self):
        first = make_comment(self.post, self.commenter, body="First")
        second = make_comment(self.post, self.author, body="Second")
        third = make_comment(self.post, self.commenter, body="Third")
        same_time = timezone.now()
        Comment.objects.filter(pk__in=[first.pk, second.pk, third.pk]).update(
            created_at=same_time
        )

        self.assertEqual(
            list(Comment.objects.filter(post=self.post)),
            [first, second, third],
        )

    def test_str_contains_body_preview_and_author(self):
        body = "x" * 45 + " trailing words"
        comment = make_comment(self.post, self.commenter, body=body)

        self.assertEqual(str(comment), f"{body[:40]} - grace")

    def test_deleting_post_or_author_cascades_comments(self):
        other_commenter = make_user("linus")
        first = make_comment(self.post, self.commenter)
        second = make_comment(self.post, other_commenter)

        first.delete()
        self.assertFalse(Comment.objects.filter(pk=first.pk).exists())
        self.assertTrue(Comment.objects.filter(pk=second.pk).exists())

        self.post.delete()
        self.assertEqual(Comment.objects.count(), 0)


class CommentFormTests(TestCase):
    def test_valid_body_is_stripped(self):
        form = CommentForm(data={"body": "  A thoughtful comment.  "})

        self.assertTrue(form.is_valid())
        self.assertEqual(form.cleaned_data["body"], "A thoughtful comment.")

    def test_blank_body_is_rejected(self):
        form = CommentForm(data={"body": "   "})

        self.assertFalse(form.is_valid())
        self.assertIn("body", form.errors)

    def test_banned_word_and_overlong_body_are_rejected(self):
        banned = CommentForm(data={"body": "This is porn content."})
        too_long = CommentForm(data={"body": "x" * 1001})

        self.assertFalse(banned.is_valid())
        self.assertEqual(banned.errors["body"], [FORBIDDEN_CONTENT_ERROR])
        self.assertFalse(too_long.is_valid())
        self.assertIn("body", too_long.errors)


class CommentCreateViewTests(TestCase):
    def setUp(self):
        self.author = make_user("ada")
        self.commenter = make_user("grace")
        self.other = make_user("linus")
        self.post = make_post(self.author, body="A post worth discussing.")
        self.url = reverse("feed:comment_create", args=[self.post.pk])
        self.detail_url = reverse("feed:detail", args=[self.post.pk])
        self.login_url = reverse("accounts:login")

    def test_anonymous_post_redirects_to_login(self):
        response = self.client.post(self.url, {"body": "Anonymous comment."})

        self.assertRedirects(response, f"{self.login_url}?next={self.url}")
        self.assertEqual(Comment.objects.count(), 0)

    def test_valid_comment_creates_comment_and_redirects_with_anchor(self):
        self.client.force_login(self.commenter)

        response = self.client.post(
            self.url, {"body": "  Nice post.  "}, follow=True
        )

        comment = Comment.objects.get()
        expected = f"{self.detail_url}#comment-{comment.pk}"
        self.assertRedirects(response, expected)
        self.assertEqual(comment.post, self.post)
        self.assertEqual(comment.author, self.commenter)
        self.assertEqual(comment.body, "Nice post.")
        self.assertContains(response, "Comment posted.")
        self.assertContains(response, f'id="comment-{comment.pk}"')
        self.assertContains(response, "Nice post.")

    def test_empty_body_rerenders_detail_with_error(self):
        self.client.force_login(self.commenter)

        response = self.client.post(self.url, {"body": "   "})

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "feed/feed_detail.html")
        self.assertEqual(response.context["post"], self.post)
        self.assertIn("body", response.context["comment_form"].errors)
        self.assertContains(response, "A post worth discussing.")
        self.assertContains(response, "This field is required.")
        self.assertEqual(Comment.objects.count(), 0)

    def test_banned_word_is_rejected_on_create(self):
        self.client.force_login(self.commenter)

        response = self.client.post(self.url, {"body": "This is porn."})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["comment_form"].errors["body"],
            [FORBIDDEN_CONTENT_ERROR],
        )
        self.assertContains(response, FORBIDDEN_CONTENT_ERROR)
        self.assertEqual(Comment.objects.count(), 0)

    def test_body_longer_than_one_thousand_characters_is_rejected(self):
        self.client.force_login(self.commenter)

        response = self.client.post(self.url, {"body": "x" * 1001})

        self.assertEqual(response.status_code, 200)
        self.assertIn("body", response.context["comment_form"].errors)
        self.assertEqual(Comment.objects.count(), 0)

    def test_comment_author_cannot_be_spoofed(self):
        self.client.force_login(self.commenter)

        response = self.client.post(
            self.url,
            {"body": "Legitimate comment.", "author": self.author.pk},
        )

        comment = Comment.objects.get()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(comment.author, self.commenter)
        self.assertEqual(comment.post, self.post)

    def test_create_on_unknown_post_returns_404(self):
        self.client.force_login(self.commenter)

        response = self.client.post(
            reverse("feed:comment_create", args=[999999]),
            {"body": "Comment on missing post."},
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(Comment.objects.count(), 0)


class CommentEditViewTests(TestCase):
    def setUp(self):
        self.author = make_user("ada")
        self.commenter = make_user("grace")
        self.other = make_user("linus")
        self.post = make_post(self.author)
        self.comment = make_comment(
            self.post, self.commenter, body="Original comment."
        )
        self.url = reverse(
            "feed:comment_edit", args=[self.post.pk, self.comment.pk]
        )
        self.detail_url = reverse("feed:detail", args=[self.post.pk])
        self.login_url = reverse("accounts:login")

    def test_anonymous_get_and_post_redirect_to_login(self):
        expected = f"{self.login_url}?next={self.url}"

        get_response = self.client.get(self.url)
        post_response = self.client.post(self.url, {"body": "Changed."})

        self.assertRedirects(get_response, expected)
        self.assertRedirects(post_response, expected)
        self.comment.refresh_from_db()
        self.assertEqual(self.comment.body, "Original comment.")

    def test_author_get_shows_prefilled_form(self):
        self.client.force_login(self.commenter)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "feed/comment_form.html")
        self.assertEqual(response.context["comment"], self.comment)
        self.assertContains(response, "Original comment.")
        self.assertContains(response, "Edit comment")
        self.assertContains(response, f'action="{self.url}"')

    def test_author_post_updates_comment_and_redirects_with_anchor(self):
        self.client.force_login(self.commenter)

        response = self.client.post(
            self.url, {"body": "Updated comment."}, follow=True
        )

        self.comment.refresh_from_db()
        self.assertEqual(self.comment.body, "Updated comment.")
        self.assertRedirects(
            response, f"{self.detail_url}#comment-{self.comment.pk}"
        )
        self.assertContains(response, "Comment updated.")
        self.assertContains(response, "Updated comment.")

    def test_non_author_gets_403_on_get_and_post(self):
        self.client.force_login(self.other)

        get_response = self.client.get(self.url)
        post_response = self.client.post(self.url, {"body": "Hijacked."})

        self.assertEqual(get_response.status_code, 403)
        self.assertEqual(post_response.status_code, 403)
        self.comment.refresh_from_db()
        self.assertEqual(self.comment.body, "Original comment.")

    def test_superuser_can_edit_any_comment(self):
        admin = User.objects.create_superuser(
            username="root",
            email="root@example.com",
            password="another-strong-password-123",
        )
        self.client.force_login(admin)

        response = self.client.post(self.url, {"body": "Moderated comment."})

        self.comment.refresh_from_db()
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.comment.body, "Moderated comment.")

    def test_banned_word_is_rejected_on_edit(self):
        self.client.force_login(self.commenter)

        response = self.client.post(self.url, {"body": "This is porn."})

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "feed/comment_form.html")
        self.assertEqual(
            response.context["form"].errors["body"],
            [FORBIDDEN_CONTENT_ERROR],
        )
        self.assertContains(response, FORBIDDEN_CONTENT_ERROR)
        self.comment.refresh_from_db()
        self.assertEqual(self.comment.body, "Original comment.")

    def test_mismatched_post_or_unknown_comment_returns_404(self):
        self.client.force_login(self.commenter)
        other_post = make_post(self.author, body="Another post.")

        wrong_post = self.client.get(
            reverse("feed:comment_edit", args=[other_post.pk, self.comment.pk])
        )
        missing_comment = self.client.get(
            reverse("feed:comment_edit", args=[self.post.pk, 999999])
        )

        self.assertEqual(wrong_post.status_code, 404)
        self.assertEqual(missing_comment.status_code, 404)


class CommentDeleteViewTests(TestCase):
    def setUp(self):
        self.author = make_user("ada")
        self.commenter = make_user("grace")
        self.other = make_user("linus")
        self.post = make_post(self.author)
        self.comment = make_comment(
            self.post, self.commenter, body="Comment to delete."
        )
        self.url = reverse(
            "feed:comment_delete", args=[self.post.pk, self.comment.pk]
        )
        self.detail_url = reverse("feed:detail", args=[self.post.pk])
        self.login_url = reverse("accounts:login")

    def test_anonymous_post_redirects_to_login(self):
        response = self.client.post(self.url)

        self.assertRedirects(response, f"{self.login_url}?next={self.url}")
        self.assertTrue(Comment.objects.filter(pk=self.comment.pk).exists())

    def test_logged_in_get_returns_405(self):
        self.client.force_login(self.commenter)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 405)
        self.assertTrue(Comment.objects.filter(pk=self.comment.pk).exists())

    def test_comment_author_can_delete_comment(self):
        self.client.force_login(self.commenter)

        response = self.client.post(self.url, follow=True)

        self.assertRedirects(response, self.detail_url)
        self.assertFalse(Comment.objects.filter(pk=self.comment.pk).exists())
        self.assertContains(response, "Comment deleted.")
        self.assertNotContains(response, "Comment to delete.")

    def test_post_author_can_delete_comment_on_own_post(self):
        self.client.force_login(self.author)

        response = self.client.post(self.url)

        self.assertRedirects(response, self.detail_url)
        self.assertFalse(Comment.objects.filter(pk=self.comment.pk).exists())

    def test_unrelated_user_gets_403(self):
        self.client.force_login(self.other)

        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 403)
        self.assertTrue(Comment.objects.filter(pk=self.comment.pk).exists())

    def test_superuser_can_delete_any_comment(self):
        admin = User.objects.create_superuser(
            username="root",
            email="root@example.com",
            password="another-strong-password-123",
        )
        self.client.force_login(admin)

        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 302)
        self.assertFalse(Comment.objects.filter(pk=self.comment.pk).exists())

    def test_mismatched_post_or_unknown_comment_returns_404(self):
        self.client.force_login(self.commenter)
        other_post = make_post(self.author, body="Another post.")

        wrong_post = self.client.post(
            reverse("feed:comment_delete", args=[other_post.pk, self.comment.pk])
        )
        missing_comment = self.client.post(
            reverse("feed:comment_delete", args=[self.post.pk, 999999])
        )

        self.assertEqual(wrong_post.status_code, 404)
        self.assertEqual(missing_comment.status_code, 404)
        self.assertTrue(Comment.objects.filter(pk=self.comment.pk).exists())


class CommentDetailTests(TestCase):
    def setUp(self):
        self.author = make_user("ada")
        self.commenter = make_user("grace")
        self.other = make_user("linus")
        self.post = make_post(self.author, body="A post about philosophy.")
        self.detail_url = reverse("feed:detail", args=[self.post.pk])
        self.create_url = reverse("feed:comment_create", args=[self.post.pk])

    def test_detail_shows_comments_oldest_first_with_author_and_anchors(self):
        first = make_comment(self.post, self.commenter, body="First comment")
        second = make_comment(self.post, self.other, body="Second comment")

        response = self.client.get(self.detail_url)

        self.assertContains(response, "Comments (2)")
        self.assertContains(response, f'id="comment-{first.pk}"')
        self.assertContains(response, f'id="comment-{second.pk}"')
        html = response.content.decode()
        self.assertLess(html.index("First comment"), html.index("Second comment"))
        self.assertContains(
            response,
            reverse("accounts:profile_public", args=[self.commenter.username]),
        )
        self.assertContains(response, "comment-date")
        self.assertEqual(len(response.context["comments"]), 2)

    def test_detail_empty_state_and_anonymous_login_hint(self):
        response = self.client.get(self.detail_url)

        self.assertContains(response, "Comments (0)")
        self.assertContains(response, "No comments yet.")
        self.assertContains(response, "Log in to comment.")
        self.assertContains(
            response, f'href="{reverse("accounts:login")}?next={self.detail_url}"'
        )
        self.assertNotContains(response, f'action="{self.create_url}"')

    def test_logged_in_detail_shows_add_comment_form(self):
        self.client.force_login(self.other)

        response = self.client.get(self.detail_url)

        self.assertContains(response, "Add a comment")
        self.assertContains(response, f'action="{self.create_url}"')
        self.assertContains(response, 'name="body"')
        self.assertContains(response, 'maxlength="1000"')
        self.assertContains(response, "Post comment")
        self.assertContains(
            response, "Up to 1000 characters. No adult, sexual, or nude content."
        )
        self.assertNotContains(response, "Log in to comment.")

    def test_edit_and_delete_controls_follow_comment_ownership(self):
        comment = make_comment(self.post, self.commenter, body="Owned comment.")
        edit_url = reverse(
            "feed:comment_edit", args=[self.post.pk, comment.pk]
        )
        delete_url = reverse(
            "feed:comment_delete", args=[self.post.pk, comment.pk]
        )

        self.client.force_login(self.commenter)
        author_response = self.client.get(self.detail_url)
        self.assertContains(author_response, f'href="{edit_url}"')
        self.assertContains(author_response, f'action="{delete_url}"')
        self.assertContains(author_response, ">Edit</a>")
        self.assertContains(author_response, ">Delete</button>")

        self.client.force_login(self.other)
        unrelated_response = self.client.get(self.detail_url)
        self.assertNotContains(unrelated_response, edit_url)
        self.assertNotContains(unrelated_response, delete_url)

        self.client.logout()
        anonymous_response = self.client.get(self.detail_url)
        self.assertNotContains(anonymous_response, edit_url)
        self.assertNotContains(anonymous_response, delete_url)

    def test_post_author_can_moderate_but_not_edit_others_comments(self):
        comment = make_comment(self.post, self.commenter, body="Moderated.")
        edit_url = reverse(
            "feed:comment_edit", args=[self.post.pk, comment.pk]
        )
        delete_url = reverse(
            "feed:comment_delete", args=[self.post.pk, comment.pk]
        )
        self.client.force_login(self.author)

        response = self.client.get(self.detail_url)

        self.assertContains(response, f'action="{delete_url}"')
        self.assertContains(response, ">Delete</button>")
        self.assertNotContains(response, edit_url)
        self.assertNotContains(response, ">Edit</a>")


class CommentFeedListTests(TestCase):
    def setUp(self):
        self.author = make_user("ada")
        self.commenter = make_user("grace")
        self.other = make_user("linus")
        self.post = make_post(self.author, body="Post with discussion.")
        self.detail_url = reverse("feed:detail", args=[self.post.pk])
        self.feed_url = reverse("feed:list")

    def test_post_card_shows_like_and_comment_counts_linking_to_detail(self):
        Like.objects.create(post=self.post, user=self.author)
        Like.objects.create(post=self.post, user=self.other)
        for index in range(3):
            make_comment(self.post, self.commenter, body=f"Comment {index}")

        response = self.client.get(self.feed_url)

        self.assertContains(
            response,
            f'class="post-stat like-count" href="{self.detail_url}">2 likes</a>',
        )
        self.assertContains(
            response,
            f'class="post-stat comment-count" href="{self.detail_url}#comments">3 comments</a>',
        )

    def test_comment_and_like_counts_stay_accurate_with_distinct_joins(self):
        Like.objects.create(post=self.post, user=self.author)
        Like.objects.create(post=self.post, user=self.other)
        for index in range(3):
            make_comment(self.post, self.commenter, body=f"Comment {index}")

        response = self.client.get(self.feed_url)

        post = response.context["posts"][0]
        self.assertEqual(post.like_count, 2)
        self.assertEqual(post.comment_count, 3)
        self.assertContains(response, "2 likes")
        self.assertContains(response, "3 comments")
        self.assertNotContains(response, "6 likes")

    def test_feed_list_comment_counts_have_no_n_plus_one(self):
        for index in range(7):
            post = make_post(self.author, body=f"Post {index}")
            Like.objects.create(post=post, user=self.commenter)
            make_comment(post, self.commenter, body=f"Comment A on {index}")
            make_comment(post, self.other, body=f"Comment B on {index}")

        with CaptureQueriesContext(connection) as queries:
            response = self.client.get(self.feed_url)

        self.assertEqual(response.status_code, 200)
        self.assertLessEqual(len(queries), 4)
        self.assertEqual(len(response.context["posts"]), 8)
        for post in response.context["posts"]:
            if post.pk == self.post.pk:
                continue
            self.assertEqual(post.like_count, 1)
            self.assertEqual(post.comment_count, 2)
        self.assertContains(response, "2 comments")

    def test_following_feed_cards_show_comment_counts(self):
        Follow.objects.create(follower=self.other, following=self.author)
        for index in range(3):
            make_comment(self.post, self.commenter, body=f"Comment {index}")
        self.client.force_login(self.other)

        response = self.client.get(reverse("feed:following"))

        post = response.context["posts"][0]
        self.assertEqual(post.comment_count, 3)
        self.assertContains(response, "3 comments")

    def test_detail_card_count_matches_comment_section_heading(self):
        make_comment(self.post, self.commenter, body="One")
        make_comment(self.post, self.other, body="Two")

        response = self.client.get(self.detail_url)

        post = response.context["post"]
        self.assertEqual(post.comment_count, 2)
        self.assertContains(response, "2 comments")
        self.assertContains(response, "Comments (2)")


class FeedNotificationWiringTests(TestCase):
    def setUp(self):
        self.author = make_user("ada")
        self.actor = make_user("grace")
        self.other = make_user("linus")
        self.post = make_post(self.author, body="A post about art.")
        self.like_url = reverse("feed:like_toggle", args=[self.post.pk])
        self.comment_url = reverse("feed:comment_create", args=[self.post.pk])
        self.detail_url = reverse("feed:detail", args=[self.post.pk])

    def test_new_like_notifies_post_author(self):
        self.client.force_login(self.actor)

        response = self.client.post(self.like_url, {"next": self.detail_url})

        self.assertEqual(response.status_code, 302)
        notification = Notification.objects.get()
        self.assertEqual(notification.recipient, self.author)
        self.assertEqual(notification.actor, self.actor)
        self.assertEqual(notification.verb, "like")
        self.assertEqual(notification.target_url, f"/feed/{self.post.pk}/")
        self.assertEqual(notification.message, "grace liked your post")
        self.assertFalse(notification.is_read)

    def test_unlike_keeps_the_historical_notification(self):
        self.client.force_login(self.actor)
        self.client.post(self.like_url, {"next": self.detail_url})
        self.assertEqual(Notification.objects.count(), 1)

        self.client.post(self.like_url, {"next": self.detail_url})

        self.assertFalse(
            Like.objects.filter(post=self.post, user=self.actor).exists()
        )
        self.assertEqual(Notification.objects.count(), 1)
        self.assertEqual(Notification.objects.get().verb, "like")

    def test_liking_again_after_unlike_notifies_again(self):
        self.client.force_login(self.actor)
        self.client.post(self.like_url, {"next": self.detail_url})
        self.client.post(self.like_url, {"next": self.detail_url})
        self.client.post(self.like_url, {"next": self.detail_url})

        self.assertEqual(Notification.objects.filter(verb="like").count(), 2)

    def test_self_like_creates_no_notification(self):
        self.client.force_login(self.author)

        self.client.post(self.like_url, {"next": self.detail_url})

        self.assertTrue(
            Like.objects.filter(post=self.post, user=self.author).exists()
        )
        self.assertEqual(Notification.objects.count(), 0)

    def test_new_comment_notifies_post_author_with_anchor_url(self):
        self.client.force_login(self.actor)

        response = self.client.post(
            self.comment_url, {"body": "Great point."}
        )

        comment = Comment.objects.get()
        self.assertEqual(response.status_code, 302)
        notification = Notification.objects.get()
        self.assertEqual(notification.recipient, self.author)
        self.assertEqual(notification.actor, self.actor)
        self.assertEqual(notification.verb, "comment")
        self.assertEqual(
            notification.target_url,
            f"/feed/{self.post.pk}/#comment-{comment.pk}",
        )
        self.assertEqual(
            notification.message, "grace commented on your post"
        )

    def test_self_comment_creates_no_notification(self):
        self.client.force_login(self.author)

        self.client.post(self.comment_url, {"body": "Adding context."})

        self.assertEqual(Comment.objects.count(), 1)
        self.assertEqual(Notification.objects.count(), 0)

    def test_invalid_comment_creates_no_notification(self):
        self.client.force_login(self.actor)

        self.client.post(self.comment_url, {"body": "This is porn."})

        self.assertEqual(Comment.objects.count(), 0)
        self.assertEqual(Notification.objects.count(), 0)

    def test_comment_edit_and_delete_do_not_create_more_notifications(self):
        self.client.force_login(self.actor)
        self.client.post(self.comment_url, {"body": "Original comment."})
        comment = Comment.objects.get()
        self.assertEqual(Notification.objects.count(), 1)

        self.client.post(
            reverse("feed:comment_edit", args=[self.post.pk, comment.pk]),
            {"body": "Updated comment."},
        )
        self.client.post(
            reverse("feed:comment_delete", args=[self.post.pk, comment.pk])
        )

        self.assertEqual(Notification.objects.count(), 1)


class CommentLikeModelTests(TestCase):
    def setUp(self):
        self.author = make_user("ada")
        self.commenter = make_user("grace")
        self.other = make_user("linus")
        self.post = make_post(self.author)
        self.comment = make_comment(self.post, self.commenter)

    def test_comment_like_can_be_created(self):
        like = CommentLike.objects.create(comment=self.comment, user=self.other)

        self.assertEqual(like.comment, self.comment)
        self.assertEqual(like.user, self.other)
        self.assertIsNotNone(like.created_at)
        self.assertEqual(list(self.comment.likes.all()), [like])
        self.assertEqual(list(self.other.comment_likes.all()), [like])

    def test_unique_constraint_prevents_duplicate_comment_like(self):
        CommentLike.objects.create(comment=self.comment, user=self.other)

        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                CommentLike.objects.create(comment=self.comment, user=self.other)

        self.assertEqual(
            CommentLike.objects.filter(comment=self.comment, user=self.other).count(), 1
        )

    def test_str_representation(self):
        like = CommentLike.objects.create(comment=self.comment, user=self.other)

        self.assertEqual(
            str(like),
            f"{self.other.username} likes comment {self.comment.pk}",
        )


class CommentLikeToggleTests(TestCase):
    def setUp(self):
        self.author = make_user("ada")
        self.commenter = make_user("grace")
        self.other = make_user("linus")
        self.post = make_post(self.author)
        self.comment = make_comment(self.post, self.commenter)
        self.url = reverse("feed:comment_like_toggle", args=[self.comment.pk])

    def test_anonymous_post_redirects_to_login(self):
        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)
        self.assertEqual(CommentLike.objects.count(), 0)

    def test_get_is_not_allowed(self):
        self.client.force_login(self.other)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 405)

    def test_nonexistent_comment_returns_404(self):
        self.client.force_login(self.other)

        response = self.client.post(
            reverse("feed:comment_like_toggle", args=[999999])
        )

        self.assertEqual(response.status_code, 404)

    def test_like_creates_row_and_redirects_to_comment_anchor(self):
        self.client.force_login(self.other)

        response = self.client.post(self.url)

        self.assertRedirects(
            response,
            f"{reverse('feed:detail', args=[self.post.pk])}#comment-{self.comment.pk}",
            fetch_redirect_response=False,
        )
        self.assertEqual(CommentLike.objects.count(), 1)
        self.assertTrue(
            CommentLike.objects.filter(comment=self.comment, user=self.other).exists()
        )

    def test_unlike_removes_row(self):
        CommentLike.objects.create(comment=self.comment, user=self.other)
        self.client.force_login(self.other)

        response = self.client.post(self.url)

        self.assertRedirects(
            response,
            f"{reverse('feed:detail', args=[self.post.pk])}#comment-{self.comment.pk}",
            fetch_redirect_response=False,
        )
        self.assertEqual(CommentLike.objects.count(), 0)

    def test_same_user_double_like_does_not_create_duplicate(self):
        self.client.force_login(self.other)

        # Two POSTs toggle like -> unlike; no duplicate row is ever created.
        self.client.post(self.url)
        self.client.post(self.url)

        self.assertEqual(
            CommentLike.objects.filter(comment=self.comment, user=self.other).count(), 0
        )
        self.assertEqual(CommentLike.objects.count(), 0)

    def test_different_users_can_like_same_comment(self):
        CommentLike.objects.create(comment=self.comment, user=self.author)
        self.client.force_login(self.other)

        self.client.post(self.url)

        self.assertEqual(CommentLike.objects.filter(comment=self.comment).count(), 2)

    def test_race_condition_duplicate_create_is_handled(self):
        """Concurrent toggle create should not 500 and must not create duplicates."""
        self.client.force_login(self.other)

        def raise_integrity(*args, **kwargs):
            # Simulate the race: another request inserted the same row first and
            # our insert hits the unique constraint.
            raise IntegrityError

        with patch(
            "feed.views.CommentLike.objects.create",
            side_effect=raise_integrity,
        ):
            response = self.client.post(self.url)

        self.assertEqual(response.status_code, 302)
        self.assertLessEqual(
            CommentLike.objects.filter(comment=self.comment, user=self.other).count(), 1
        )

    def test_toggle_does_not_emit_django_messages(self):
        self.client.force_login(self.other)

        response = self.client.post(self.url, follow=True)

        self.assertEqual(list(response.context["messages"]), [])

    def test_toggle_does_not_create_notification(self):
        self.client.force_login(self.other)

        self.client.post(self.url)

        self.assertEqual(Notification.objects.count(), 0)


class CommentLikeTemplateTests(TestCase):
    def setUp(self):
        self.author = make_user("ada")
        self.commenter = make_user("grace")
        self.other = make_user("linus")
        self.post = make_post(self.author)
        self.comment = make_comment(self.post, self.commenter, body="A liked comment")
        self.detail_url = reverse("feed:detail", args=[self.post.pk])

    def test_anonymous_sees_like_count_but_not_like_button(self):
        CommentLike.objects.create(comment=self.comment, user=self.other)

        response = self.client.get(self.detail_url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "1 like")
        self.assertNotContains(response, "Like comment by")
        self.assertNotContains(
            response, reverse("feed:comment_like_toggle", args=[self.comment.pk])
        )

    def test_logged_in_user_sees_like_button_and_count(self):
        self.client.force_login(self.other)

        response = self.client.get(self.detail_url)

        self.assertContains(response, "0 likes")
        self.assertContains(
            response,
            f'action="{reverse("feed:comment_like_toggle", args=[self.comment.pk])}"',
        )
        self.assertContains(response, "Like comment by grace")

    def test_button_shows_unlike_when_user_has_liked(self):
        CommentLike.objects.create(comment=self.comment, user=self.other)
        self.client.force_login(self.other)

        response = self.client.get(self.detail_url)

        self.assertContains(response, "Unlike comment by grace")
        self.assertNotContains(response, "Like comment by grace")

    def test_user_can_like_own_comment(self):
        self.client.force_login(self.commenter)

        response = self.client.get(self.detail_url)
        self.assertContains(response, "Like comment by grace")

        toggle = self.client.post(
            reverse("feed:comment_like_toggle", args=[self.comment.pk])
        )

        self.assertEqual(toggle.status_code, 302)
        self.assertTrue(
            CommentLike.objects.filter(comment=self.comment, user=self.commenter).exists()
        )

    def test_like_counts_render_per_comment(self):
        second = make_comment(self.post, self.author, body="Second comment")
        CommentLike.objects.create(comment=self.comment, user=self.other)
        CommentLike.objects.create(comment=self.comment, user=self.author)
        CommentLike.objects.create(comment=second, user=self.other)

        response = self.client.get(self.detail_url)

        self.assertContains(response, "2 likes")
        self.assertContains(response, "1 like")

    def test_invalid_comment_rerender_preserves_comment_like_state(self):
        CommentLike.objects.create(comment=self.comment, user=self.other)
        self.client.force_login(self.other)

        response = self.client.post(
            reverse("feed:comment_create", args=[self.post.pk]),
            {"body": "This is porn."},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Unlike comment by grace")
        self.assertContains(response, "1 like")


class CommentLikeQueryTests(TestCase):
    def setUp(self):
        self.author = make_user("ada")
        self.commenter = make_user("grace")
        self.other = make_user("linus")
        self.post = make_post(self.author)

    def test_post_detail_comment_like_query_count_stays_flat_as_comments_grow(self):
        for i in range(3):
            comment = make_comment(self.post, self.commenter, body=f"Comment {i}")
            if i == 0:
                CommentLike.objects.create(comment=comment, user=self.other)

        self.client.force_login(self.other)
        with CaptureQueriesContext(connection) as small:
            response = self.client.get(reverse("feed:detail", args=[self.post.pk]))
        self.assertEqual(response.status_code, 200)
        small_count = len(small)

        for i in range(3, 10):
            comment = make_comment(self.post, self.commenter, body=f"Comment {i}")
            if i % 2 == 0:
                CommentLike.objects.create(comment=comment, user=self.other)

        with CaptureQueriesContext(connection) as large:
            response = self.client.get(reverse("feed:detail", args=[self.post.pk]))
        self.assertEqual(response.status_code, 200)
        large_count = len(large)

        self.assertLessEqual(large_count, small_count + 2)

    def test_post_detail_annotates_comment_like_counts(self):
        comment = make_comment(self.post, self.commenter)
        CommentLike.objects.create(comment=comment, user=self.other)

        response = self.client.get(reverse("feed:detail", args=[self.post.pk]))

        comments = response.context["comments"]
        self.assertEqual(len(comments), 1)
        self.assertTrue(hasattr(comments[0], "like_count"))
        self.assertEqual(comments[0].like_count, 1)

    def test_feed_list_comment_count_unchanged_by_comment_likes(self):
        """Comment likes must not affect post-card comment counts."""
        comment = make_comment(self.post, self.commenter)
        CommentLike.objects.create(comment=comment, user=self.other)
        CommentLike.objects.create(comment=comment, user=self.author)

        response = self.client.get(reverse("feed:list"))

        posts = list(response.context["posts"])
        self.assertEqual(posts[0].comment_count, 1)
        # no comment-like aggregate exposed on feed cards
        self.assertNotContains(response, "comment-like")


class CommentLikeIntegrationTests(TestCase):
    def test_full_comment_like_flow(self):
        author = make_user("ada")
        commenter = make_user("grace")
        liker = make_user("linus")
        post = make_post(author)
        comment = make_comment(post, commenter, body="Flow comment")
        toggle_url = reverse("feed:comment_like_toggle", args=[comment.pk])
        detail_url = reverse("feed:detail", args=[post.pk])

        self.client.force_login(liker)
        like_response = self.client.post(toggle_url)
        self.assertEqual(like_response.status_code, 302)
        self.assertEqual(CommentLike.objects.filter(comment=comment).count(), 1)

        detail = self.client.get(detail_url)
        self.assertContains(detail, "1 like")
        self.assertContains(detail, "Unlike comment by grace")

        unlike_response = self.client.post(toggle_url)
        self.assertEqual(unlike_response.status_code, 302)
        self.assertEqual(CommentLike.objects.filter(comment=comment).count(), 0)

        detail_after = self.client.get(detail_url)
        self.assertContains(detail_after, "0 likes")
        self.assertContains(detail_after, "Like comment by grace")


class CommentThreadingModelTests(TestCase):
    def setUp(self):
        self.author = make_user("ada")
        self.commenter = make_user("grace")
        self.replier = make_user("linus")
        self.post = make_post(self.author)

    def test_comment_parent_defaults_to_none(self):
        comment = make_comment(self.post, self.commenter)
        self.assertIsNone(comment.parent_id)
        self.assertIsNone(comment.parent)

    def test_reply_sets_parent_and_related_name(self):
        parent = make_comment(self.post, self.commenter, body="Parent")
        reply = Comment.objects.create(
            post=self.post, author=self.replier, body="Reply", parent=parent
        )
        self.assertEqual(reply.parent, parent)
        self.assertEqual(list(parent.replies.all()), [reply])

    def test_deleting_top_level_comment_cascades_to_replies(self):
        parent = make_comment(self.post, self.commenter, body="Parent")
        Comment.objects.create(post=self.post, author=self.replier, body="R1", parent=parent)
        Comment.objects.create(post=self.post, author=self.author, body="R2", parent=parent)
        self.assertEqual(Comment.objects.count(), 3)

        parent.delete()

        self.assertEqual(Comment.objects.count(), 0)

    def test_deleting_post_cascades_to_comments_and_replies(self):
        parent = make_comment(self.post, self.commenter, body="Parent")
        Comment.objects.create(post=self.post, author=self.replier, body="R1", parent=parent)
        self.post.delete()
        self.assertEqual(Comment.objects.count(), 0)


class CommentReplyCreateTests(TestCase):
    def setUp(self):
        self.author = make_user("ada")
        self.commenter = make_user("grace")
        self.replier = make_user("linus")
        self.post = make_post(self.author)
        self.parent = make_comment(self.post, self.commenter, body="Parent comment")
        self.url = reverse("feed:comment_reply_create", args=[self.post.pk, self.parent.pk])

    def test_anonymous_post_redirects_to_login(self):
        response = self.client.post(self.url, {"body": "A reply"})
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)
        self.assertEqual(Comment.objects.filter(parent=self.parent).count(), 0)

    def test_get_not_allowed(self):
        self.client.force_login(self.replier)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 405)

    def test_nonexistent_post_returns_404(self):
        self.client.force_login(self.replier)
        url = reverse("feed:comment_reply_create", args=[999999, self.parent.pk])
        response = self.client.post(url, {"body": "A reply"})
        self.assertEqual(response.status_code, 404)

    def test_nonexistent_parent_returns_404(self):
        self.client.force_login(self.replier)
        url = reverse("feed:comment_reply_create", args=[self.post.pk, 999999])
        response = self.client.post(url, {"body": "A reply"})
        self.assertEqual(response.status_code, 404)

    def test_parent_from_different_post_returns_404(self):
        other_post = make_post(self.author, body="Other post")
        self.client.force_login(self.replier)
        url = reverse("feed:comment_reply_create", args=[other_post.pk, self.parent.pk])
        response = self.client.post(url, {"body": "A reply"})
        self.assertEqual(response.status_code, 404)
        self.assertEqual(Comment.objects.filter(parent=self.parent).count(), 0)

    def test_reply_to_reply_is_rejected_and_not_created(self):
        reply = Comment.objects.create(
            post=self.post, author=self.replier, body="First reply", parent=self.parent
        )
        self.client.force_login(self.author)
        url = reverse("feed:comment_reply_create", args=[self.post.pk, reply.pk])
        response = self.client.post(url, {"body": "Reply to reply"})
        # should not create a nested reply
        self.assertEqual(Comment.objects.filter(parent=reply).count(), 0)
        self.assertEqual(Comment.objects.count(), 2)
        # view redirects with error message
        self.assertEqual(response.status_code, 302)
        self.assertIn(f"#comment-{reply.pk}", response.url)

    def test_valid_reply_creates_comment_and_redirects_to_anchor(self):
        self.client.force_login(self.replier)
        response = self.client.post(self.url, {"body": "A thoughtful reply"})
        self.assertEqual(Comment.objects.filter(parent=self.parent).count(), 1)
        reply = Comment.objects.get(parent=self.parent)
        self.assertEqual(reply.author, self.replier)
        self.assertEqual(reply.post, self.post)
        self.assertEqual(reply.body, "A thoughtful reply")
        self.assertRedirects(
            response,
            reverse("feed:detail", args=[self.post.pk]) + f"#comment-{reply.pk}",
            fetch_redirect_response=False,
        )

    def test_empty_body_shows_error_and_does_not_create_reply(self):
        self.client.force_login(self.replier)
        response = self.client.post(self.url, {"body": "   "})
        self.assertEqual(response.status_code, 200)
        form = response.context["reply_form"]
        self.assertIn("body", form.errors)
        self.assertEqual(Comment.objects.filter(parent=self.parent).count(), 0)

    def test_banned_word_rejected(self):
        self.client.force_login(self.replier)
        response = self.client.post(self.url, {"body": "This is porn."})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Comment.objects.filter(parent=self.parent).count(), 0)

    def test_body_over_1000_chars_rejected(self):
        self.client.force_login(self.replier)
        response = self.client.post(self.url, {"body": "a" * 1001})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Comment.objects.filter(parent=self.parent).count(), 0)

    def test_hidden_parent_returns_404(self):
        self.parent.is_hidden = True
        self.parent.save(update_fields=["is_hidden"])
        self.client.force_login(self.replier)
        response = self.client.post(self.url, {"body": "Replying"})
        self.assertEqual(response.status_code, 404)
        self.assertEqual(Comment.objects.filter(parent_id=self.parent.pk).count(), 0)


class CommentThreadingTemplateTests(TestCase):
    def setUp(self):
        self.author = make_user("ada")
        self.commenter = make_user("grace")
        self.replier = make_user("linus")
        self.post = make_post(self.author)
        self.parent = make_comment(self.post, self.commenter, body="Parent comment")
        self.reply = Comment.objects.create(
            post=self.post, author=self.replier, body="Reply comment", parent=self.parent
        )
        self.detail_url = reverse("feed:detail", args=[self.post.pk])

    def test_replies_render_under_parent_and_are_indented(self):
        response = self.client.get(self.detail_url)
        self.assertContains(response, "Parent comment")
        self.assertContains(response, "Reply comment")
        self.assertContains(response, 'class="comment-replies"')
        # reply appears after parent in HTML
        content = response.content.decode()
        self.assertLess(content.find("Parent comment"), content.find("Reply comment"))

    def test_logged_in_user_sees_reply_form_for_top_level_comment(self):
        self.client.force_login(self.author)
        response = self.client.get(self.detail_url)
        self.assertContains(
            response,
            f'action="{reverse("feed:comment_reply_create", args=[self.post.pk, self.parent.pk])}"',
        )
        self.assertContains(response, f'Reply to {self.commenter.username}')

    def test_reply_has_no_reply_form(self):
        self.client.force_login(self.author)
        response = self.client.get(self.detail_url)
        # no reply-create action for the reply comment (only for parent)
        self.assertNotContains(
            response,
            f'action="{reverse("feed:comment_reply_create", args=[self.post.pk, self.reply.pk])}"',
        )

    def test_anonymous_sees_login_to_reply_link(self):
        response = self.client.get(self.detail_url)
        self.assertContains(response, "Log in to reply.")
        self.assertNotContains(
            response,
            f'action="{reverse("feed:comment_reply_create", args=[self.post.pk, self.parent.pk])}"',
        )

    def test_comment_count_includes_replies(self):
        response = self.client.get(self.detail_url)
        self.assertContains(response, "Comments (2)")

    def test_feed_card_comment_count_includes_replies(self):
        # 1 parent + 1 reply = 2
        response = self.client.get(reverse("feed:list"))
        self.assertContains(response, "2 comments")


class CommentReplyDeleteTests(TestCase):
    def setUp(self):
        self.author = make_user("ada")
        self.commenter = make_user("grace")
        self.replier = make_user("linus")
        self.post = make_post(self.author)
        self.parent = make_comment(self.post, self.commenter, body="Parent")
        self.reply = Comment.objects.create(
            post=self.post, author=self.replier, body="Reply", parent=self.parent
        )

    def test_deleting_parent_deletes_replies(self):
        self.client.force_login(self.commenter)
        response = self.client.post(
            reverse("feed:comment_delete", args=[self.post.pk, self.parent.pk])
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Comment.objects.count(), 0)

    def test_deleting_reply_keeps_parent(self):
        self.client.force_login(self.replier)
        response = self.client.post(
            reverse("feed:comment_delete", args=[self.post.pk, self.reply.pk])
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Comment.objects.filter(pk=self.parent.pk).exists())
        self.assertFalse(Comment.objects.filter(pk=self.reply.pk).exists())


class CommentReplyQueryTests(TestCase):
    def test_post_detail_query_count_stays_flat_as_replies_grow(self):
        author = make_user("ada")
        commenter = make_user("grace")
        replier = make_user("linus")
        post = make_post(author)
        for i in range(3):
            parent = make_comment(post, commenter, body=f"Parent {i}")
            Comment.objects.create(post=post, author=replier, body=f"Reply {i}", parent=parent)

        with CaptureQueriesContext(connection) as small:
            response = self.client.get(reverse("feed:detail", args=[post.pk]))
        self.assertEqual(response.status_code, 200)
        small_count = len(small)

        for i in range(3, 8):
            parent = make_comment(post, commenter, body=f"Parent {i}")
            for j in range(2):
                Comment.objects.create(post=post, author=replier, body=f"Reply {i}-{j}", parent=parent)

        with CaptureQueriesContext(connection) as large:
            response = self.client.get(reverse("feed:detail", args=[post.pk]))
        self.assertEqual(response.status_code, 200)
        large_count = len(large)

        self.assertLessEqual(large_count, small_count + 2)


class CommentReplyNotificationTests(TestCase):
    def setUp(self):
        self.post_author = make_user("ada")
        self.commenter = make_user("grace")
        self.replier = make_user("linus")
        self.post = make_post(self.post_author)
        self.parent = make_comment(self.post, self.commenter, body="Parent")
        self.url = reverse("feed:comment_reply_create", args=[self.post.pk, self.parent.pk])

    def test_reply_notifies_parent_comment_author(self):
        self.client.force_login(self.replier)
        self.client.post(self.url, {"body": "Reply here"})
        reply = Comment.objects.get(parent=self.parent)
        note = Notification.objects.get(recipient=self.commenter, verb="comment")
        self.assertEqual(note.actor, self.replier)
        self.assertEqual(note.message, "linus replied to your comment")
        self.assertEqual(note.target_url, f"/feed/{self.post.pk}/#comment-{reply.pk}")

    def test_self_reply_does_not_notify(self):
        self.client.force_login(self.commenter)
        self.client.post(self.url, {"body": "Replying to myself"})
        self.assertFalse(Notification.objects.filter(recipient=self.commenter).exists())

    def test_reply_to_comment_on_own_post_notifies_parent_author_only(self):
        # post author comments on own post; someone replies -> notify commenter (post author), not double
        own_parent = make_comment(self.post, self.post_author, body="Author comment")
        self.client.force_login(self.replier)
        url = reverse("feed:comment_reply_create", args=[self.post.pk, own_parent.pk])
        self.client.post(url, {"body": "Reply to author"})
        self.assertEqual(Notification.objects.filter(recipient=self.post_author, verb="comment").count(), 1)
        note = Notification.objects.get(recipient=self.post_author, verb="comment")
        self.assertEqual(note.message, "linus replied to your comment")


class CommentReplyLikeTests(TestCase):
    def test_liking_a_reply_works(self):
        author = make_user("ada")
        commenter = make_user("grace")
        replier = make_user("linus")
        liker = make_user("marie")
        post = make_post(author)
        parent = make_comment(post, commenter, body="Parent")
        reply = Comment.objects.create(post=post, author=replier, body="Reply", parent=parent)

        self.client.force_login(liker)
        response = self.client.post(reverse("feed:comment_like_toggle", args=[reply.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(CommentLike.objects.filter(comment=reply, user=liker).exists())

        detail = self.client.get(reverse("feed:detail", args=[post.pk]))
        self.assertContains(detail, "Reply")
        self.assertContains(detail, "1 like")
