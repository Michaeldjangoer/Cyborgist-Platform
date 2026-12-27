import tempfile
from datetime import datetime, timedelta, timezone as dt_timezone
from io import BytesIO
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import connection
from django.template.loader import get_template
from django.test import SimpleTestCase, TestCase, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from feed.constants import POST_CATEGORIES

from .constants import (
    COURSE_CATEGORIES,
    FORBIDDEN_CONTENT_ERROR,
    contains_forbidden_content,
)
from .forms import IMAGE_TOO_LARGE_ERROR, MAX_IMAGE_SIZE_BYTES
from .models import Course, Lesson
from .video import get_video_embed

User = get_user_model()

RULE_REMINDER = (
    "No adult/sexual/nude content. Topics: Art, Science, Technology, "
    "Sports, Philosophy, Personal Development."
)


def make_user(username, **extra):
    """Create a user with an unusable password (tests use force_login)."""
    data = {"username": username, "email": f"{username}@example.com"}
    data.update(extra)
    return User.objects.create_user(**data)


def make_course(created_by, **extra):
    data = {
        "title": "Intro to Astronomy",
        "description": "A friendly tour of the night sky and the science behind it.",
        "category": "science",
        "is_published": True,
    }
    data.update(extra)
    return Course.objects.create(created_by=created_by, **data)


def make_lesson(course, **extra):
    data = {
        "title": "Finding the North Star",
        "body": "Look north and find the Big Dipper; the pointer stars lead to Polaris.",
        "order": 1,
    }
    data.update(extra)
    return Lesson.objects.create(course=course, **data)


def make_png(name="cover.png"):
    buffer = BytesIO()
    Image.new("RGB", (4, 4), (15, 107, 92)).save(buffer, format="PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


def make_oversized_png(name="huge-cover.png"):
    buffer = BytesIO()
    Image.new("RGB", (4, 4), (15, 107, 92)).save(buffer, format="PNG")
    data = buffer.getvalue() + b"\0" * (MAX_IMAGE_SIZE_BYTES + 1)
    return SimpleUploadedFile(name, data, content_type="image/png")


class CourseConstantsTests(SimpleTestCase):
    def test_course_categories_reuse_the_feed_categories(self):
        self.assertIs(COURSE_CATEGORIES, POST_CATEGORIES)
        self.assertEqual(COURSE_CATEGORIES, POST_CATEGORIES)

    def test_allowed_categories_are_exactly_the_cyborgist_topics(self):
        self.assertEqual(
            [value for value, _label in COURSE_CATEGORIES],
            [
                "art",
                "science",
                "technology",
                "sports",
                "philosophy",
                "personal_development",
                "general",
            ],
        )

    def test_forbidden_content_guardrail_is_shared_with_feed(self):
        self.assertTrue(contains_forbidden_content("This is porn."))
        self.assertFalse(contains_forbidden_content("A lesson on the history of Sussex."))
        self.assertEqual(
            FORBIDDEN_CONTENT_ERROR, "This content is not allowed on Cyborgist."
        )


class CourseModelTests(TestCase):
    def setUp(self):
        self.author = make_user("ada")
        self.other = make_user("grace")

    def test_course_defaults_and_str(self):
        course = Course.objects.create(
            title="Quiet Defaults",
            description="A course with only the required fields.",
            created_by=self.author,
        )

        self.assertEqual(course.category, "general")
        self.assertEqual(course.get_category_display(), "General")
        self.assertFalse(course.is_published)
        self.assertEqual(course.created_by, self.author)
        self.assertIsNotNone(course.created_at)
        self.assertIsNotNone(course.updated_at)
        self.assertFalse(course.cover_image)
        self.assertEqual(str(course), "Quiet Defaults")

    def test_model_categories_match_the_shared_choices(self):
        self.assertEqual(Course._meta.get_field("category").choices, COURSE_CATEGORIES)
        self.assertEqual(Course._meta.get_field("category").default, "general")

    def test_slug_is_generated_from_title_on_first_save(self):
        course = make_course(self.author, title="Intro to Astronomy: Part 1!")

        self.assertEqual(course.slug, "intro-to-astronomy-part-1")

    def test_slug_collisions_get_numeric_suffixes(self):
        first = make_course(self.author, title="Mindful Sketching")
        second = make_course(self.other, title="Mindful Sketching")
        third = make_course(self.author, title="Mindful Sketching")

        self.assertEqual(first.slug, "mindful-sketching")
        self.assertEqual(second.slug, "mindful-sketching-2")
        self.assertEqual(third.slug, "mindful-sketching-3")

    def test_slug_falls_back_to_course_when_title_has_no_slug_characters(self):
        first = make_course(self.author, title="!!!")
        second = make_course(self.author, title="???")

        self.assertEqual(first.slug, "course")
        self.assertEqual(second.slug, "course-2")

    def test_long_title_collisions_keep_slug_within_max_length(self):
        first = make_course(self.author, title="A" * 200)
        second = make_course(self.other, title="A" * 200)

        self.assertEqual(len(first.slug), 200)
        self.assertEqual(len(second.slug), 202)
        self.assertLessEqual(len(second.slug), 220)
        self.assertTrue(second.slug.endswith("-2"))
        self.assertNotEqual(first.slug, second.slug)

    def test_slug_does_not_change_when_title_is_edited(self):
        course = make_course(self.author, title="Intro to Astronomy")
        original_slug = course.slug

        course.title = "Advanced Astronomy and Astrophotography"
        course.save()
        course.refresh_from_db()

        self.assertEqual(course.slug, original_slug)
        self.assertEqual(course.title, "Advanced Astronomy and Astrophotography")
        self.assertEqual(course.slug, "intro-to-astronomy")

    def test_resaving_never_appends_another_suffix(self):
        course = make_course(self.author, title="Repeatable")

        course.description = "Updated description."
        course.save()
        course.save()
        course.refresh_from_db()

        self.assertEqual(course.slug, "repeatable")

    def test_get_absolute_url_returns_courses_slug_path(self):
        course = make_course(self.author, title="Intro to Astronomy")

        self.assertEqual(course.get_absolute_url(), "/courses/intro-to-astronomy/")
        self.assertEqual(course.get_absolute_url(), reverse("courses:detail", args=[course.slug]))

    def test_ordering_is_newest_first(self):
        older = make_course(self.author, title="Older Course", is_published=True)
        newer = make_course(self.author, title="Newer Course", is_published=True)
        now = timezone.now()
        Course.objects.filter(pk=older.pk).update(created_at=now - timedelta(days=2))
        Course.objects.filter(pk=newer.pk).update(created_at=now)

        self.assertEqual(list(Course.objects.all()), [newer, older])

    def test_courses_created_related_name(self):
        course = make_course(self.author)

        self.assertEqual(list(self.author.courses_created.all()), [course])

    def test_deleting_a_course_cascades_to_lessons(self):
        course = make_course(self.author)
        make_lesson(course)

        course.delete()

        self.assertEqual(Course.objects.count(), 0)
        self.assertEqual(Lesson.objects.count(), 0)


class LessonModelTests(TestCase):
    def setUp(self):
        self.author = make_user("ada")
        self.course = make_course(self.author)
        self.other_course = make_course(self.author, title="Another Course")

    def test_lesson_defaults_and_str(self):
        lesson = Lesson.objects.create(
            course=self.course,
            title="Meet the Moon",
            body="The Moon reflects sunlight and shows phases through the month.",
        )

        self.assertEqual(lesson.order, 0)
        self.assertEqual(lesson.video_url, "")
        self.assertIsNotNone(lesson.created_at)
        self.assertIsNotNone(lesson.updated_at)
        self.assertEqual(str(lesson), "Intro to Astronomy — Meet the Moon")

    def test_lessons_are_ordered_by_course_then_order_then_id(self):
        lesson_b = make_lesson(self.course, title="B", order=2)
        lesson_a1 = make_lesson(self.course, title="A1", order=1)
        lesson_a2 = make_lesson(self.course, title="A2", order=1)
        math_first = make_lesson(self.other_course, title="Math first", order=0)
        lesson_zero = make_lesson(self.course, title="Zero", order=0)

        self.assertEqual(Lesson._meta.ordering, ["course", "order", "id"])
        self.assertEqual(
            list(Lesson.objects.filter(course=self.course)),
            [lesson_zero, lesson_a1, lesson_a2, lesson_b],
        )
        self.assertEqual(
            list(self.course.lessons.all()),
            [lesson_zero, lesson_a1, lesson_a2, lesson_b],
        )
        self.assertEqual(list(self.other_course.lessons.all()), [math_first])

    def test_lessons_related_name(self):
        lesson = make_lesson(self.course)

        self.assertEqual(list(self.course.lessons.all()), [lesson])

    def test_deleting_a_lesson_leaves_the_course(self):
        lesson = make_lesson(self.course)

        lesson.delete()

        self.assertTrue(Course.objects.filter(pk=self.course.pk).exists())
        self.assertEqual(Lesson.objects.count(), 0)


class CourseListTests(TestCase):
    def setUp(self):
        self.author = make_user("ada")
        self.other = make_user("grace")
        self.url = reverse("courses:list")

    def test_empty_state_for_anonymous_users(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "courses/course_list.html")
        self.assertContains(response, "No courses yet. Be the first to create one.")
        self.assertContains(response, f'href="{reverse("accounts:login")}"')
        self.assertNotContains(response, reverse("courses:create"))
        self.assertNotContains(response, "New course")

    def test_logged_in_empty_state_offers_new_course_button(self):
        self.client.force_login(self.author)

        response = self.client.get(self.url)

        self.assertContains(response, "No courses yet. Be the first to create one.")
        self.assertContains(response, f'href="{reverse("courses:create")}"')
        self.assertContains(response, "New course")

    def test_new_course_button_shown_with_courses_for_logged_in_users(self):
        make_course(self.author)
        self.client.force_login(self.author)

        response = self.client.get(self.url)

        self.assertContains(response, f'href="{reverse("courses:create")}"')
        self.assertContains(response, "New course")

    def test_only_published_courses_are_listed(self):
        published = make_course(self.author, title="Public Course", is_published=True)
        make_course(self.author, title="Secret Draft", is_published=False)

        for user in (None, self.author, self.other):
            if user is None:
                self.client.logout()
            else:
                self.client.force_login(user)
            with self.subTest(viewer=user):
                response = self.client.get(self.url)
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, published.title)
                self.assertNotContains(response, "Secret Draft")

    def test_courses_are_listed_newest_first(self):
        older = make_course(self.author, title="Older Course", is_published=True)
        newer = make_course(self.author, title="Newer Course", is_published=True)
        middle = make_course(self.author, title="Middle Course", is_published=True)
        now = timezone.now()
        Course.objects.filter(pk=older.pk).update(created_at=now - timedelta(days=3))
        Course.objects.filter(pk=middle.pk).update(created_at=now - timedelta(days=1))
        Course.objects.filter(pk=newer.pk).update(created_at=now)

        response = self.client.get(self.url)

        self.assertEqual(
            [course.title for course in response.context["courses"]],
            ["Newer Course", "Middle Course", "Older Course"],
        )
        html = response.content.decode("utf-8")
        self.assertLess(html.index("Newer Course"), html.index("Middle Course"))
        self.assertLess(html.index("Middle Course"), html.index("Older Course"))

    def test_pagination_shows_twenty_per_page(self):
        for index in range(25):
            make_course(self.author, title=f"Course Number {index:02d}", is_published=True)

        first = self.client.get(self.url)
        second = self.client.get(self.url, {"page": 2})
        third = self.client.get(self.url, {"page": 3})

        self.assertEqual(first.status_code, 200)
        self.assertEqual(len(first.context["courses"]), 20)
        self.assertEqual(first.context["page_obj"].paginator.num_pages, 2)
        self.assertEqual(len(second.context["courses"]), 5)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(third.status_code, 404)
        self.assertContains(first, "Page 1 of 2")
        self.assertContains(second, "Page 2 of 2")

    def test_unpublished_courses_do_not_count_towards_pagination(self):
        for index in range(21):
            make_course(
                self.author,
                title=f"Hidden Course {index:02d}",
                is_published=False,
            )
        make_course(self.author, title="The Only Public Course", is_published=True)

        response = self.client.get(self.url)

        self.assertEqual(len(response.context["courses"]), 1)
        self.assertEqual(response.context["page_obj"].paginator.num_pages, 1)

    def test_card_shows_course_details_and_links(self):
        old_date = datetime(2026, 1, 15, 12, 0, tzinfo=dt_timezone.utc)
        course = make_course(
            self.author,
            title="Visual Design Basics",
            description="Describing layout, colour, and typography. " * 8,
            category="art",
            is_published=True,
        )
        Course.objects.filter(pk=course.pk).update(created_at=old_date)

        response = self.client.get(self.url)

        self.assertContains(response, f'href="{course.get_absolute_url()}"')
        self.assertContains(response, "Visual Design Basics")
        self.assertContains(response, "Art")
        self.assertContains(response, course.description[:139] + "\u2026")
        self.assertNotContains(response, course.description)
        self.assertContains(response, self.author.username)
        self.assertContains(
            response,
            f'href="{reverse("accounts:profile_public", args=[self.author.username])}"',
        )
        self.assertContains(response, "January 15, 2026")

    def test_description_preview_is_truncated_to_about_140_characters(self):
        course = make_course(
            self.author,
            description="x" * 400,
            is_published=True,
        )

        response = self.client.get(self.url)

        self.assertContains(response, "x" * 139 + "\u2026")
        self.assertNotContains(response, "x" * 141)
        self.assertEqual(len(course.description), 400)

    def test_list_uses_select_related_to_avoid_n_plus_one_queries(self):
        for index in range(5):
            author = make_user(f"member{index}")
            make_course(author, title=f"Course by Member {index}", is_published=True)

        with CaptureQueriesContext(connection) as queries:
            response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertLessEqual(len(queries), 3)
        for index in range(5):
            self.assertContains(response, f"member{index}")

    def test_cover_image_renders_on_card(self):
        course = make_course(self.author, title="Course With Cover", is_published=True)
        course.cover_image = "courses/2026/12/cover.png"
        course.save(update_fields=["cover_image"])

        response = self.client.get(self.url)

        self.assertContains(response, f'src="{course.cover_image.url}"')
        self.assertContains(response, 'class="course-cover"')
        self.assertContains(response, 'alt="Cover image for Course With Cover"')


class CourseDetailTests(TestCase):
    def setUp(self):
        self.author = make_user("ada")
        self.other = make_user("grace")
        self.superuser = make_user("root", is_staff=True, is_superuser=True)
        self.published = make_course(
            self.author,
            title="Intro to Astronomy",
            description="A friendly tour of the night sky.",
            category="science",
            is_published=True,
        )
        self.unpublished = make_course(
            self.author,
            title="Unfinished Draft",
            description="Still being written.",
            is_published=False,
        )
        self.lesson = make_lesson(self.published, title="Finding the North Star", order=1)
        self.second_lesson = make_lesson(
            self.published,
            title="Phases of the Moon",
            body="The Moon cycles through phases over about 29.5 days.",
            order=2,
        )
        self.draft_lesson = make_lesson(self.unpublished, title="Draft Lesson")

    def test_published_course_is_visible_to_anonymous_users(self):
        response = self.client.get(self.published.get_absolute_url())

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "courses/course_detail.html")
        self.assertContains(response, "Intro to Astronomy")
        self.assertContains(response, "A friendly tour of the night sky.")
        self.assertContains(response, "Science")
        self.assertContains(response, self.author.username)
        self.assertContains(response, self.lesson.title)
        self.assertContains(response, self.second_lesson.title)
        self.assertContains(
            response,
            f'href="{reverse("courses:lesson_detail", args=[self.published.slug, self.lesson.pk])}"',
        )
        self.assertContains(
            response,
            f'href="{reverse("courses:lesson_detail", args=[self.published.slug, self.second_lesson.pk])}"',
        )

    def test_course_lessons_are_listed_in_order_on_detail_page(self):
        first = make_lesson(self.published, title="First In Order", order=0)
        response = self.client.get(self.published.get_absolute_url())

        html = response.content.decode("utf-8")
        self.assertLess(html.index(first.title), html.index(self.lesson.title))
        self.assertLess(html.index(self.lesson.title), html.index(self.second_lesson.title))

    def test_detail_shows_cover_image_and_created_date(self):
        course = make_course(self.author, title="Covered Course", is_published=True)
        course.cover_image = "courses/2026/12/cover.png"
        course.save(update_fields=["cover_image"])

        response = self.client.get(course.get_absolute_url())

        self.assertContains(response, 'class="course-detail-cover"')
        self.assertContains(response, f'src="{course.cover_image.url}"')
        self.assertContains(response, "Created")

    def test_course_without_lessons_shows_empty_lessons_state(self):
        empty_course = make_course(self.author, title="Empty Course", is_published=True)

        response = self.client.get(empty_course.get_absolute_url())

        self.assertContains(response, "No lessons yet.")

    def test_unpublished_course_is_404_for_anonymous_users(self):
        response = self.client.get(self.unpublished.get_absolute_url())

        self.assertEqual(response.status_code, 404)

    def test_unpublished_course_is_404_for_non_author_users(self):
        self.client.force_login(self.other)

        response = self.client.get(self.unpublished.get_absolute_url())

        self.assertEqual(response.status_code, 404)

    def test_unpublished_course_is_visible_to_its_author(self):
        self.client.force_login(self.author)

        response = self.client.get(self.unpublished.get_absolute_url())

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Unfinished Draft")
        self.assertContains(response, "This course is unpublished.")
        self.assertContains(response, self.draft_lesson.title)

    def test_unpublished_course_is_visible_to_superuser(self):
        self.client.force_login(self.superuser)

        response = self.client.get(self.unpublished.get_absolute_url())

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Unfinished Draft")

    def test_author_sees_edit_add_lesson_and_delete_controls(self):
        self.client.force_login(self.author)

        response = self.client.get(self.published.get_absolute_url())

        self.assertContains(response, f'href="{reverse("courses:edit", args=[self.published.slug])}"')
        self.assertContains(response, "Edit course")
        self.assertContains(
            response,
            f'href="{reverse("courses:lesson_create", args=[self.published.slug])}"',
        )
        self.assertContains(response, "Add lesson")
        self.assertContains(
            response,
            f'action="{reverse("courses:delete", args=[self.published.slug])}"',
        )

    def test_anonymous_users_do_not_see_author_controls(self):
        response = self.client.get(self.published.get_absolute_url())

        self.assertNotContains(response, reverse("courses:edit", args=[self.published.slug]))
        self.assertNotContains(response, "Edit course")
        self.assertNotContains(response, "Add lesson")
        self.assertNotContains(response, f'action="{reverse("courses:delete", args=[self.published.slug])}"')

    def test_other_logged_in_users_do_not_see_author_controls(self):
        self.client.force_login(self.other)

        response = self.client.get(self.published.get_absolute_url())

        self.assertNotContains(response, "Edit course")
        self.assertNotContains(response, "Add lesson")
        self.assertNotContains(response, f'action="{reverse("courses:delete", args=[self.published.slug])}"')

    def test_superuser_sees_author_controls(self):
        self.client.force_login(self.superuser)

        response = self.client.get(self.published.get_absolute_url())

        self.assertContains(response, "Edit course")
        self.assertContains(response, "Add lesson")

    def test_unknown_course_slug_returns_404(self):
        response = self.client.get(reverse("courses:detail", args=["does-not-exist"]))

        self.assertEqual(response.status_code, 404)


class CourseCreateTests(TestCase):
    def setUp(self):
        self.author = make_user("ada")
        self.other = make_user("grace")
        self.url = reverse("courses:create")

    def test_anonymous_users_are_redirected_to_login(self):
        get_response = self.client.get(self.url)
        post_response = self.client.post(
            self.url,
            {"title": "Anonymous Course", "description": "Should not be created."},
        )

        expected = f'{reverse("accounts:login")}?next={self.url}'
        self.assertRedirects(get_response, expected)
        self.assertRedirects(post_response, expected)
        self.assertEqual(Course.objects.count(), 0)

    def test_create_form_renders_fields_and_rule_reminder(self):
        self.client.force_login(self.author)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "courses/course_form.html")
        self.assertContains(response, RULE_REMINDER)
        self.assertContains(response, 'enctype="multipart/form-data"')
        self.assertContains(response, "New course")
        for field_name in (
            "title",
            "description",
            "category",
            "cover_image",
            "is_published",
        ):
            self.assertContains(response, f'name="{field_name}"')

    def test_valid_create_redirects_to_detail_and_shows_message(self):
        self.client.force_login(self.author)

        response = self.client.post(
            self.url,
            {
                "title": "  Intro to Astronomy  ",
                "description": "  A friendly tour of the night sky.  ",
                "category": "science",
                "is_published": "on",
            },
            follow=True,
        )

        course = Course.objects.get()
        self.assertRedirects(response, course.get_absolute_url())
        self.assertContains(response, "Course created.")
        self.assertEqual(course.title, "Intro to Astronomy")
        self.assertEqual(course.description, "A friendly tour of the night sky.")
        self.assertEqual(course.category, "science")
        self.assertTrue(course.is_published)
        self.assertEqual(course.created_by, self.author)
        self.assertEqual(course.slug, "intro-to-astronomy")

    def test_unchecked_publish_box_creates_an_unpublished_course(self):
        self.client.force_login(self.author)

        response = self.client.post(
            self.url,
            {
                "title": "Work in Progress",
                "description": "Only visible to its author for now.",
                "category": "art",
            },
            follow=True,
        )

        course = Course.objects.get()
        self.assertRedirects(response, course.get_absolute_url())
        self.assertFalse(course.is_published)
        self.assertContains(response, "This course is unpublished.")

    def test_omitted_category_falls_back_to_general(self):
        self.client.force_login(self.author)

        response = self.client.post(
            self.url,
            {"title": "General Studies", "description": "A bit of everything."},
        )

        course = Course.objects.get()
        self.assertRedirects(response, course.get_absolute_url())
        self.assertEqual(course.category, "general")

    def test_invalid_category_is_rejected(self):
        self.client.force_login(self.author)

        response = self.client.post(
            self.url,
            {
                "title": "Politics Course",
                "description": "Not an allowed topic.",
                "category": "politics",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("category", response.context["form"].errors)
        self.assertEqual(Course.objects.count(), 0)

    def test_blank_title_and_description_are_rejected(self):
        self.client.force_login(self.author)

        response = self.client.post(self.url, {"title": "   ", "description": "   "})

        self.assertEqual(response.status_code, 200)
        self.assertIn("title", response.context["form"].errors)
        self.assertIn("description", response.context["form"].errors)
        self.assertEqual(Course.objects.count(), 0)

    def test_banned_word_in_title_is_rejected(self):
        self.client.force_login(self.author)

        response = self.client.post(
            self.url,
            {
                "title": "Porn for Beginners",
                "description": "A normal description.",
                "category": "art",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["form"].errors["title"], [FORBIDDEN_CONTENT_ERROR]
        )
        self.assertEqual(Course.objects.count(), 0)

    def test_banned_word_in_description_is_rejected(self):
        self.client.force_login(self.author)

        response = self.client.post(
            self.url,
            {
                "title": "Art History",
                "description": "This course includes nude paintings.",
                "category": "art",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["form"].errors["description"],
            [FORBIDDEN_CONTENT_ERROR],
        )
        self.assertEqual(Course.objects.count(), 0)

    def test_banned_phrase_is_rejected_case_insensitively(self):
        self.client.force_login(self.author)

        response = self.client.post(
            self.url,
            {
                "title": "Media Course",
                "description": "We will study ADULT CONTENT rules.",
                "category": "general",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["form"].errors["description"],
            [FORBIDDEN_CONTENT_ERROR],
        )
        self.assertEqual(Course.objects.count(), 0)

    def test_ordinary_word_containing_flagged_substring_is_allowed(self):
        self.client.force_login(self.author)

        response = self.client.post(
            self.url,
            {
                "title": "Local History of Sussex",
                "description": "A calm look at the region's art and science history.",
                "category": "art",
            },
        )

        course = Course.objects.get()
        self.assertRedirects(response, course.get_absolute_url())
        self.assertEqual(course.title, "Local History of Sussex")

    def test_description_longer_than_three_thousand_characters_is_rejected(self):
        self.client.force_login(self.author)

        response = self.client.post(
            self.url,
            {"title": "Too Long", "description": "x" * 3001, "category": "art"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("description", response.context["form"].errors)
        self.assertEqual(Course.objects.count(), 0)

    def test_description_of_exactly_three_thousand_characters_is_accepted(self):
        self.client.force_login(self.author)

        response = self.client.post(
            self.url,
            {"title": "Just Right", "description": "x" * 3000, "category": "art"},
        )

        course = Course.objects.get()
        self.assertRedirects(response, course.get_absolute_url())
        self.assertEqual(len(course.description), 3000)

    def test_created_by_cannot_be_spoofed_in_form_data(self):
        self.client.force_login(self.author)

        response = self.client.post(
            self.url,
            {
                "title": "Legitimate Course",
                "description": "Created by the signed-in member.",
                "category": "science",
                "created_by": self.other.pk,
            },
        )

        course = Course.objects.get()
        self.assertRedirects(response, course.get_absolute_url())
        self.assertEqual(course.created_by, self.author)

    def test_any_logged_in_member_can_create_a_course(self):
        self.client.force_login(self.other)

        response = self.client.post(
            self.url,
            {
                "title": "Member Course",
                "description": "Any logged-in member can create a course.",
                "category": "technology",
                "is_published": "on",
            },
        )

        course = Course.objects.get()
        self.assertRedirects(response, course.get_absolute_url())
        self.assertEqual(course.created_by, self.other)

    def test_uploading_png_cover_saves_image_and_renders_it(self):
        self.client.force_login(self.author)
        with tempfile.TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                response = self.client.post(
                    self.url,
                    {
                        "title": "Course With Cover",
                        "description": "A course with a cover image.",
                        "category": "science",
                        "is_published": "on",
                        "cover_image": make_png("cover.png"),
                    },
                )

                course = Course.objects.get()
                self.assertRedirects(response, course.get_absolute_url())
                self.assertTrue(course.cover_image.name.startswith("courses/"))
                self.assertTrue(
                    (Path(media_root) / course.cover_image.name).is_file()
                )
                detail = self.client.get(course.get_absolute_url())
                self.assertContains(detail, f'src="{course.cover_image.url}"')
                listing = self.client.get(reverse("courses:list"))
                self.assertContains(listing, f'src="{course.cover_image.url}"')

    def test_non_image_cover_upload_is_rejected(self):
        self.client.force_login(self.author)
        bad_file = SimpleUploadedFile(
            "notes.txt", b"this is not an image", content_type="text/plain"
        )

        response = self.client.post(
            self.url,
            {
                "title": "Bad Cover",
                "description": "A course with a non-image upload.",
                "category": "art",
                "cover_image": bad_file,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("cover_image", response.context["form"].errors)
        self.assertEqual(Course.objects.count(), 0)

    def test_cover_image_larger_than_five_megabytes_is_rejected(self):
        self.client.force_login(self.author)

        response = self.client.post(
            self.url,
            {
                "title": "Oversized Cover",
                "description": "A course with an oversized cover image.",
                "category": "art",
                "cover_image": make_oversized_png("huge-cover.png"),
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["form"].errors["cover_image"],
            [IMAGE_TOO_LARGE_ERROR],
        )
        self.assertEqual(Course.objects.count(), 0)


class CourseUpdateTests(TestCase):
    def setUp(self):
        self.author = make_user("ada")
        self.other = make_user("grace")
        self.superuser = make_user("root", is_staff=True, is_superuser=True)
        self.course = make_course(
            self.author,
            title="Intro to Astronomy",
            description="Original description.",
            category="science",
            is_published=False,
        )
        self.url = reverse("courses:edit", args=[self.course.slug])

    def test_anonymous_users_are_redirected_to_login(self):
        get_response = self.client.get(self.url)
        post_response = self.client.post(
            self.url,
            {
                "title": "Hijacked",
                "description": "Should not change anything.",
                "category": "art",
            },
        )

        expected = f'{reverse("accounts:login")}?next={self.url}'
        self.assertRedirects(get_response, expected)
        self.assertRedirects(post_response, expected)
        self.course.refresh_from_db()
        self.assertEqual(self.course.title, "Intro to Astronomy")

    def test_non_author_is_forbidden_on_get_and_post(self):
        self.client.force_login(self.other)

        get_response = self.client.get(self.url)
        post_response = self.client.post(
            self.url,
            {
                "title": "Hijacked",
                "description": "Should not change anything.",
                "category": "art",
            },
        )

        self.assertEqual(get_response.status_code, 403)
        self.assertEqual(post_response.status_code, 403)
        self.course.refresh_from_db()
        self.assertEqual(self.course.title, "Intro to Astronomy")
        self.assertEqual(self.course.description, "Original description.")

    def test_author_sees_prefilled_edit_form_and_rule_reminder(self):
        self.client.force_login(self.author)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "courses/course_form.html")
        self.assertContains(response, "Edit course")
        self.assertContains(response, RULE_REMINDER)
        self.assertContains(response, "Intro to Astronomy")
        self.assertContains(response, "Original description.")

    def test_author_edit_updates_course_and_keeps_slug_when_title_changes(self):
        self.client.force_login(self.author)
        original_slug = self.course.slug

        response = self.client.post(
            self.url,
            {
                "title": "Advanced Astronomy",
                "description": "Updated description.",
                "category": "philosophy",
                "is_published": "on",
            },
            follow=True,
        )

        self.course.refresh_from_db()
        self.assertRedirects(
            response, reverse("courses:detail", args=[original_slug])
        )
        self.assertContains(response, "Course updated.")
        self.assertEqual(self.course.title, "Advanced Astronomy")
        self.assertEqual(self.course.description, "Updated description.")
        self.assertEqual(self.course.category, "philosophy")
        self.assertTrue(self.course.is_published)
        self.assertEqual(self.course.slug, original_slug)

    def test_posted_slug_is_ignored(self):
        self.client.force_login(self.author)
        original_slug = self.course.slug

        response = self.client.post(
            self.url,
            {
                "title": "Renamed Course",
                "description": "Updated description.",
                "category": "science",
                "slug": "hijacked-slug",
            },
        )

        self.course.refresh_from_db()
        self.assertRedirects(
            response, reverse("courses:detail", args=[original_slug])
        )
        self.assertEqual(self.course.slug, original_slug)
        self.assertEqual(self.course.title, "Renamed Course")

    def test_author_can_unpublish_a_course(self):
        self.course.is_published = True
        self.course.save(update_fields=["is_published"])
        self.client.force_login(self.author)

        response = self.client.post(
            self.url,
            {
                "title": "Intro to Astronomy",
                "description": "Original description.",
                "category": "science",
            },
        )

        self.course.refresh_from_db()
        self.assertRedirects(response, self.course.get_absolute_url())
        self.assertFalse(self.course.is_published)

    def test_superuser_can_edit_any_course(self):
        self.client.force_login(self.superuser)

        response = self.client.post(
            self.url,
            {
                "title": "Edited by Admin",
                "description": "Updated by a superuser.",
                "category": "science",
                "is_published": "on",
            },
        )

        self.course.refresh_from_db()
        self.assertRedirects(response, self.course.get_absolute_url())
        self.assertEqual(self.course.title, "Edited by Admin")
        self.assertTrue(self.course.is_published)

    def test_banned_word_in_title_is_rejected_on_edit(self):
        self.client.force_login(self.author)

        response = self.client.post(
            self.url,
            {
                "title": "Erotic Astronomy",
                "description": "A normal description.",
                "category": "science",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["form"].errors["title"], [FORBIDDEN_CONTENT_ERROR]
        )
        self.course.refresh_from_db()
        self.assertEqual(self.course.title, "Intro to Astronomy")

    def test_banned_word_in_description_is_rejected_on_edit(self):
        self.client.force_login(self.author)

        response = self.client.post(
            self.url,
            {
                "title": "Intro to Astronomy",
                "description": "Now with naked photos.",
                "category": "science",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["form"].errors["description"],
            [FORBIDDEN_CONTENT_ERROR],
        )
        self.course.refresh_from_db()
        self.assertEqual(self.course.description, "Original description.")

    def test_description_over_limit_is_rejected_on_edit(self):
        self.client.force_login(self.author)

        response = self.client.post(
            self.url,
            {
                "title": "Intro to Astronomy",
                "description": "x" * 3001,
                "category": "science",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("description", response.context["form"].errors)
        self.course.refresh_from_db()
        self.assertEqual(self.course.description, "Original description.")

    def test_invalid_category_is_rejected_on_edit(self):
        self.client.force_login(self.author)

        response = self.client.post(
            self.url,
            {
                "title": "Intro to Astronomy",
                "description": "Original description.",
                "category": "celebrity gossip",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("category", response.context["form"].errors)

    def test_edit_unknown_course_returns_404(self):
        self.client.force_login(self.author)
        url = reverse("courses:edit", args=["missing-course"])

        response = self.client.get(url)

        self.assertEqual(response.status_code, 404)


class CourseDeleteTests(TestCase):
    def setUp(self):
        self.author = make_user("ada")
        self.other = make_user("grace")
        self.superuser = make_user("root", is_staff=True, is_superuser=True)
        self.course = make_course(self.author, title="Course to Delete")
        self.lesson = make_lesson(self.course)
        self.url = reverse("courses:delete", args=[self.course.slug])

    def test_anonymous_get_redirects_to_login(self):
        response = self.client.get(self.url)

        self.assertRedirects(response, f'{reverse("accounts:login")}?next={self.url}')
        self.assertTrue(Course.objects.filter(pk=self.course.pk).exists())

    def test_anonymous_post_redirects_to_login_and_keeps_course(self):
        response = self.client.post(self.url)

        self.assertRedirects(response, f'{reverse("accounts:login")}?next={self.url}')
        self.assertTrue(Course.objects.filter(pk=self.course.pk).exists())

    def test_get_is_not_allowed_even_for_author(self):
        self.client.force_login(self.author)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 405)
        self.assertTrue(Course.objects.filter(pk=self.course.pk).exists())

    def test_non_author_post_is_forbidden(self):
        self.client.force_login(self.other)

        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 403)
        self.assertTrue(Course.objects.filter(pk=self.course.pk).exists())
        self.assertTrue(Lesson.objects.filter(pk=self.lesson.pk).exists())

    def test_author_post_deletes_course_and_lessons_and_redirects(self):
        self.client.force_login(self.author)

        response = self.client.post(self.url, follow=True)

        self.assertRedirects(response, reverse("courses:list"))
        self.assertContains(response, "Course deleted.")
        self.assertFalse(Course.objects.filter(pk=self.course.pk).exists())
        self.assertFalse(Lesson.objects.filter(pk=self.lesson.pk).exists())

    def test_superuser_post_can_delete_any_course(self):
        self.client.force_login(self.superuser)

        response = self.client.post(self.url)

        self.assertRedirects(response, reverse("courses:list"))
        self.assertFalse(Course.objects.filter(pk=self.course.pk).exists())

    def test_delete_unknown_course_returns_404(self):
        self.client.force_login(self.author)
        url = reverse("courses:delete", args=["missing-course"])

        response = self.client.post(url)

        self.assertEqual(response.status_code, 404)

    def test_confirmation_delete_template_exists(self):
        self.assertIsNotNone(get_template("courses/course_confirm_delete.html"))


class LessonCreateTests(TestCase):
    def setUp(self):
        self.author = make_user("ada")
        self.other = make_user("grace")
        self.superuser = make_user("root", is_staff=True, is_superuser=True)
        self.course = make_course(self.author, title="Intro to Astronomy")
        self.url = reverse("courses:lesson_create", args=[self.course.slug])

    def test_anonymous_users_are_redirected_to_login(self):
        get_response = self.client.get(self.url)
        post_response = self.client.post(
            self.url,
            {"title": "Anonymous Lesson", "body": "Should not be created."},
        )

        expected = f'{reverse("accounts:login")}?next={self.url}'
        self.assertRedirects(get_response, expected)
        self.assertRedirects(post_response, expected)
        self.assertEqual(Lesson.objects.count(), 0)

    def test_non_author_is_forbidden_on_get_and_post(self):
        self.client.force_login(self.other)

        get_response = self.client.get(self.url)
        post_response = self.client.post(
            self.url,
            {"title": "Injected Lesson", "body": "Should not be created."},
        )

        self.assertEqual(get_response.status_code, 403)
        self.assertEqual(post_response.status_code, 403)
        self.assertEqual(Lesson.objects.count(), 0)

    def test_author_gets_lesson_form_with_rule_reminder(self):
        self.client.force_login(self.author)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "courses/lesson_form.html")
        self.assertContains(response, "Add lesson")
        self.assertContains(response, RULE_REMINDER)
        self.assertContains(response, self.course.title)
        for field_name in ("title", "body", "order", "video_url"):
            self.assertContains(response, f'name="{field_name}"')

    def test_author_creates_lesson_and_redirects_to_lesson_detail(self):
        self.client.force_login(self.author)

        response = self.client.post(
            self.url,
            {
                "title": "  Finding the North Star  ",
                "body": "  Look north and find the Big Dipper.  ",
                "order": "2",
                "video_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            },
            follow=True,
        )

        lesson = Lesson.objects.get()
        lesson_url = reverse(
            "courses:lesson_detail", args=[self.course.slug, lesson.pk]
        )
        self.assertRedirects(response, lesson_url)
        self.assertContains(response, "Lesson created.")
        self.assertEqual(lesson.course, self.course)
        self.assertEqual(lesson.title, "Finding the North Star")
        self.assertEqual(lesson.body, "Look north and find the Big Dipper.")
        self.assertEqual(lesson.order, 2)
        self.assertEqual(
            lesson.video_url, "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        )

    def test_omitted_order_defaults_to_zero(self):
        self.client.force_login(self.author)

        response = self.client.post(
            self.url,
            {"title": "Opening Lesson", "body": "Start here."},
        )

        lesson = Lesson.objects.get()
        self.assertRedirects(
            response,
            reverse("courses:lesson_detail", args=[self.course.slug, lesson.pk]),
        )
        self.assertEqual(lesson.order, 0)
        self.assertEqual(lesson.video_url, "")

    def test_negative_order_is_rejected(self):
        self.client.force_login(self.author)

        response = self.client.post(
            self.url,
            {"title": "Bad Order", "body": "Body text.", "order": "-1"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("order", response.context["form"].errors)
        self.assertEqual(Lesson.objects.count(), 0)

    def test_invalid_video_url_is_rejected(self):
        self.client.force_login(self.author)

        response = self.client.post(
            self.url,
            {
                "title": "Bad Video",
                "body": "Body text.",
                "order": "0",
                "video_url": "not-a-real-url",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("video_url", response.context["form"].errors)
        self.assertEqual(Lesson.objects.count(), 0)

    def test_banned_word_in_title_is_rejected(self):
        self.client.force_login(self.author)

        response = self.client.post(
            self.url,
            {"title": "Nude Sketching", "body": "A normal lesson body."},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["form"].errors["title"], [FORBIDDEN_CONTENT_ERROR]
        )
        self.assertEqual(Lesson.objects.count(), 0)

    def test_banned_word_in_body_is_rejected(self):
        self.client.force_login(self.author)

        response = self.client.post(
            self.url,
            {
                "title": "Art Lesson",
                "body": "We will look at pornographic material.",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["form"].errors["body"], [FORBIDDEN_CONTENT_ERROR]
        )
        self.assertEqual(Lesson.objects.count(), 0)

    def test_banned_phrase_is_rejected_case_insensitively(self):
        self.client.force_login(self.author)

        response = self.client.post(
            self.url,
            {
                "title": "Media Lesson",
                "body": "Discusses OnlyFans pages in detail.",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["form"].errors["body"], [FORBIDDEN_CONTENT_ERROR]
        )
        self.assertEqual(Lesson.objects.count(), 0)

    def test_body_longer_than_five_thousand_characters_is_rejected(self):
        self.client.force_login(self.author)

        response = self.client.post(
            self.url,
            {"title": "Too Long", "body": "x" * 5001, "order": "0"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("body", response.context["form"].errors)
        self.assertEqual(Lesson.objects.count(), 0)

    def test_body_of_exactly_five_thousand_characters_is_accepted(self):
        self.client.force_login(self.author)

        response = self.client.post(
            self.url,
            {"title": "Long But Allowed", "body": "x" * 5000, "order": "0"},
        )

        lesson = Lesson.objects.get()
        self.assertRedirects(
            response,
            reverse("courses:lesson_detail", args=[self.course.slug, lesson.pk]),
        )
        self.assertEqual(len(lesson.body), 5000)

    def test_superuser_can_add_lesson_to_any_course(self):
        self.client.force_login(self.superuser)

        response = self.client.post(
            self.url,
            {"title": "Admin Lesson", "body": "Added by a superuser.", "order": "3"},
        )

        lesson = Lesson.objects.get()
        self.assertRedirects(
            response,
            reverse("courses:lesson_detail", args=[self.course.slug, lesson.pk]),
        )
        self.assertEqual(self.course.lessons.count(), 1)

    def test_lesson_create_for_unknown_course_returns_404(self):
        self.client.force_login(self.author)
        url = reverse("courses:lesson_create", args=["missing-course"])

        response = self.client.get(url)

        self.assertEqual(response.status_code, 404)


class LessonUpdateTests(TestCase):
    def setUp(self):
        self.author = make_user("ada")
        self.other = make_user("grace")
        self.superuser = make_user("root", is_staff=True, is_superuser=True)
        self.course = make_course(self.author, title="Intro to Astronomy")
        self.lesson = make_lesson(
            self.course,
            title="Finding the North Star",
            body="Original lesson body.",
            order=1,
        )
        self.url = reverse(
            "courses:lesson_edit", args=[self.course.slug, self.lesson.pk]
        )

    def test_anonymous_users_are_redirected_to_login(self):
        get_response = self.client.get(self.url)
        post_response = self.client.post(
            self.url,
            {"title": "Hijacked", "body": "Should not change anything.", "order": "5"},
        )

        expected = f'{reverse("accounts:login")}?next={self.url}'
        self.assertRedirects(get_response, expected)
        self.assertRedirects(post_response, expected)
        self.lesson.refresh_from_db()
        self.assertEqual(self.lesson.title, "Finding the North Star")

    def test_non_author_is_forbidden_on_get_and_post(self):
        self.client.force_login(self.other)

        get_response = self.client.get(self.url)
        post_response = self.client.post(
            self.url,
            {"title": "Hijacked", "body": "Should not change anything.", "order": "5"},
        )

        self.assertEqual(get_response.status_code, 403)
        self.assertEqual(post_response.status_code, 403)
        self.lesson.refresh_from_db()
        self.assertEqual(self.lesson.title, "Finding the North Star")

    def test_author_sees_prefilled_edit_form_and_rule_reminder(self):
        self.client.force_login(self.author)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "courses/lesson_form.html")
        self.assertContains(response, "Edit lesson")
        self.assertContains(response, RULE_REMINDER)
        self.assertContains(response, "Finding the North Star")
        self.assertContains(response, "Original lesson body.")

    def test_author_edit_updates_lesson_and_redirects_to_detail(self):
        self.client.force_login(self.author)

        response = self.client.post(
            self.url,
            {
                "title": "Finding Polaris",
                "body": "Updated lesson body.",
                "order": "4",
                "video_url": "https://vimeo.com/76979871",
            },
            follow=True,
        )

        self.lesson.refresh_from_db()
        detail_url = reverse(
            "courses:lesson_detail", args=[self.course.slug, self.lesson.pk]
        )
        self.assertRedirects(response, detail_url)
        self.assertContains(response, "Lesson updated.")
        self.assertEqual(self.lesson.title, "Finding Polaris")
        self.assertEqual(self.lesson.body, "Updated lesson body.")
        self.assertEqual(self.lesson.order, 4)
        self.assertEqual(self.lesson.video_url, "https://vimeo.com/76979871")
        self.assertEqual(self.lesson.course, self.course)

    def test_banned_word_in_title_is_rejected_on_edit(self):
        self.client.force_login(self.author)

        response = self.client.post(
            self.url,
            {
                "title": "Naked Astronomy",
                "body": "A normal lesson body.",
                "order": "1",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["form"].errors["title"], [FORBIDDEN_CONTENT_ERROR]
        )
        self.lesson.refresh_from_db()
        self.assertEqual(self.lesson.title, "Finding the North Star")

    def test_banned_word_in_body_is_rejected_on_edit(self):
        self.client.force_login(self.author)

        response = self.client.post(
            self.url,
            {
                "title": "Finding the North Star",
                "body": "This lesson has explicit content.",
                "order": "1",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["form"].errors["body"], [FORBIDDEN_CONTENT_ERROR]
        )
        self.lesson.refresh_from_db()
        self.assertEqual(self.lesson.body, "Original lesson body.")

    def test_body_over_limit_is_rejected_on_edit(self):
        self.client.force_login(self.author)

        response = self.client.post(
            self.url,
            {
                "title": "Finding the North Star",
                "body": "x" * 5001,
                "order": "1",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("body", response.context["form"].errors)
        self.lesson.refresh_from_db()
        self.assertEqual(self.lesson.body, "Original lesson body.")

    def test_superuser_can_edit_any_lesson(self):
        self.client.force_login(self.superuser)

        response = self.client.post(
            self.url,
            {"title": "Admin Edited", "body": "Updated by superuser.", "order": "7"},
        )

        self.lesson.refresh_from_db()
        self.assertRedirects(
            response,
            reverse(
                "courses:lesson_detail", args=[self.course.slug, self.lesson.pk]
            ),
        )
        self.assertEqual(self.lesson.title, "Admin Edited")

    def test_lesson_from_another_course_returns_404(self):
        other_course = make_course(self.author, title="Another Course")
        url = reverse(
            "courses:lesson_edit", args=[other_course.slug, self.lesson.pk]
        )
        self.client.force_login(self.author)

        get_response = self.client.get(url)
        post_response = self.client.post(
            url,
            {"title": "Moved Lesson", "body": "Should not update.", "order": "1"},
        )

        self.assertEqual(get_response.status_code, 404)
        self.assertEqual(post_response.status_code, 404)
        self.lesson.refresh_from_db()
        self.assertEqual(self.lesson.title, "Finding the North Star")


class LessonDeleteTests(TestCase):
    def setUp(self):
        self.author = make_user("ada")
        self.other = make_user("grace")
        self.superuser = make_user("root", is_staff=True, is_superuser=True)
        self.course = make_course(self.author, title="Intro to Astronomy")
        self.lesson = make_lesson(self.course)
        self.url = reverse(
            "courses:lesson_delete", args=[self.course.slug, self.lesson.pk]
        )

    def test_anonymous_get_redirects_to_login(self):
        response = self.client.get(self.url)

        self.assertRedirects(response, f'{reverse("accounts:login")}?next={self.url}')
        self.assertTrue(Lesson.objects.filter(pk=self.lesson.pk).exists())

    def test_anonymous_post_redirects_to_login_and_keeps_lesson(self):
        response = self.client.post(self.url)

        self.assertRedirects(response, f'{reverse("accounts:login")}?next={self.url}')
        self.assertTrue(Lesson.objects.filter(pk=self.lesson.pk).exists())

    def test_get_is_not_allowed_even_for_author(self):
        self.client.force_login(self.author)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 405)
        self.assertTrue(Lesson.objects.filter(pk=self.lesson.pk).exists())

    def test_non_author_post_is_forbidden(self):
        self.client.force_login(self.other)

        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 403)
        self.assertTrue(Lesson.objects.filter(pk=self.lesson.pk).exists())

    def test_author_post_deletes_lesson_and_redirects_to_course(self):
        self.client.force_login(self.author)

        response = self.client.post(self.url, follow=True)

        self.assertRedirects(response, self.course.get_absolute_url())
        self.assertContains(response, "Lesson deleted.")
        self.assertFalse(Lesson.objects.filter(pk=self.lesson.pk).exists())
        self.assertTrue(Course.objects.filter(pk=self.course.pk).exists())

    def test_superuser_post_can_delete_any_lesson(self):
        self.client.force_login(self.superuser)

        response = self.client.post(self.url)

        self.assertRedirects(response, self.course.get_absolute_url())
        self.assertFalse(Lesson.objects.filter(pk=self.lesson.pk).exists())

    def test_lesson_from_another_course_returns_404(self):
        other_course = make_course(self.author, title="Another Course")
        url = reverse(
            "courses:lesson_delete", args=[other_course.slug, self.lesson.pk]
        )
        self.client.force_login(self.author)

        response = self.client.post(url)

        self.assertEqual(response.status_code, 404)
        self.assertTrue(Lesson.objects.filter(pk=self.lesson.pk).exists())

    def test_delete_unknown_lesson_returns_404(self):
        self.client.force_login(self.author)
        url = reverse("courses:lesson_delete", args=[self.course.slug, 999999])

        response = self.client.post(url)

        self.assertEqual(response.status_code, 404)

    def test_confirmation_delete_template_exists(self):
        self.assertIsNotNone(get_template("courses/lesson_confirm_delete.html"))


class LessonDetailTests(TestCase):
    def setUp(self):
        self.author = make_user("ada")
        self.other = make_user("grace")
        self.superuser = make_user("root", is_staff=True, is_superuser=True)
        self.published_course = make_course(
            self.author, title="Public Course", is_published=True
        )
        self.unpublished_course = make_course(
            self.author, title="Draft Course", is_published=False
        )
        self.published_lesson = make_lesson(
            self.published_course,
            title="Public Lesson",
            body="Everyone can read this lesson.",
        )
        self.draft_lesson = make_lesson(
            self.unpublished_course,
            title="Draft Lesson",
            body="Only the author and admins can read this.",
        )

    def lesson_url(self, course, lesson):
        return reverse(
            "courses:lesson_detail", args=[course.slug, lesson.pk]
        )

    def test_published_course_lesson_is_visible_to_anonymous_users(self):
        response = self.client.get(
            self.lesson_url(self.published_course, self.published_lesson)
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "courses/lesson_detail.html")
        self.assertContains(response, "Public Lesson")
        self.assertContains(response, "Everyone can read this lesson.")
        self.assertContains(response, "Public Course")
        self.assertContains(response, self.author.username)

    def test_published_course_lesson_is_visible_to_other_logged_in_users(self):
        self.client.force_login(self.other)

        response = self.client.get(
            self.lesson_url(self.published_course, self.published_lesson)
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Public Lesson")

    def test_unpublished_course_lesson_is_404_for_anonymous_users(self):
        response = self.client.get(
            self.lesson_url(self.unpublished_course, self.draft_lesson)
        )

        self.assertEqual(response.status_code, 404)

    def test_unpublished_course_lesson_is_404_for_non_author_users(self):
        self.client.force_login(self.other)

        response = self.client.get(
            self.lesson_url(self.unpublished_course, self.draft_lesson)
        )

        self.assertEqual(response.status_code, 404)

    def test_unpublished_course_lesson_is_visible_to_author(self):
        self.client.force_login(self.author)

        response = self.client.get(
            self.lesson_url(self.unpublished_course, self.draft_lesson)
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Draft Lesson")
        self.assertContains(response, "Only the author and admins can read this.")

    def test_unpublished_course_lesson_is_visible_to_superuser(self):
        self.client.force_login(self.superuser)

        response = self.client.get(
            self.lesson_url(self.unpublished_course, self.draft_lesson)
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Draft Lesson")

    def test_author_sees_lesson_edit_and_delete_controls(self):
        self.client.force_login(self.author)

        response = self.client.get(
            self.lesson_url(self.published_course, self.published_lesson)
        )

        self.assertContains(
            response,
            f'href="{reverse("courses:lesson_edit", args=[self.published_course.slug, self.published_lesson.pk])}"',
        )
        self.assertContains(response, "Edit lesson")
        self.assertContains(
            response,
            f'action="{reverse("courses:lesson_delete", args=[self.published_course.slug, self.published_lesson.pk])}"',
        )
        self.assertContains(response, "Delete lesson")

    def test_anonymous_user_does_not_see_lesson_controls(self):
        response = self.client.get(
            self.lesson_url(self.published_course, self.published_lesson)
        )

        self.assertNotContains(response, "Edit lesson")
        self.assertNotContains(response, "Delete lesson")

    def test_non_author_does_not_see_lesson_controls(self):
        self.client.force_login(self.other)

        response = self.client.get(
            self.lesson_url(self.published_course, self.published_lesson)
        )

        self.assertNotContains(response, "Edit lesson")
        self.assertNotContains(response, "Delete lesson")

    def test_superuser_sees_lesson_controls(self):
        self.client.force_login(self.superuser)

        response = self.client.get(
            self.lesson_url(self.published_course, self.published_lesson)
        )

        self.assertContains(response, "Edit lesson")
        self.assertContains(response, "Delete lesson")

    def test_lesson_under_wrong_course_slug_returns_404(self):
        other_course = make_course(self.author, title="Other Public Course")
        url = self.lesson_url(other_course, self.published_lesson)

        anon_response = self.client.get(url)
        self.client.force_login(self.author)
        author_response = self.client.get(url)

        self.assertEqual(anon_response.status_code, 404)
        self.assertEqual(author_response.status_code, 404)

    def test_unknown_lesson_returns_404(self):
        response = self.client.get(
            reverse("courses:lesson_detail", args=[self.published_course.slug, 999999])
        )

        self.assertEqual(response.status_code, 404)


class VideoHelperTests(SimpleTestCase):
    def test_youtube_watch_url_is_embedded(self):
        embed = get_video_embed("https://www.youtube.com/watch?v=dQw4w9WgXcQ")

        self.assertIsNotNone(embed)
        self.assertEqual(
            embed["src"], "https://www.youtube.com/embed/dQw4w9WgXcQ"
        )

    def test_youtube_short_url_is_embedded(self):
        embed = get_video_embed("https://youtu.be/dQw4w9WgXcQ")

        self.assertIsNotNone(embed)
        self.assertEqual(
            embed["src"], "https://www.youtube.com/embed/dQw4w9WgXcQ"
        )

    def test_vimeo_url_is_embedded(self):
        embed = get_video_embed("https://vimeo.com/76979871")

        self.assertIsNotNone(embed)
        self.assertEqual(embed["src"], "https://player.vimeo.com/video/76979871")

    def test_youtube_nocookie_embed_url_is_embedded(self):
        embed = get_video_embed(
            "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ"
        )

        self.assertIsNotNone(embed)
        self.assertEqual(
            embed["src"], "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ"
        )
        self.assertEqual(embed["host"], "youtube-nocookie.com")

    def test_player_vimeo_url_is_embedded(self):
        embed = get_video_embed("https://player.vimeo.com/video/76979871")

        self.assertIsNotNone(embed)
        self.assertEqual(embed["src"], "https://player.vimeo.com/video/76979871")
        self.assertEqual(embed["host"], "player.vimeo.com")

    def test_arbitrary_url_is_not_embedded(self):
        self.assertIsNone(get_video_embed("https://evil.example/watch"))

    def test_lookalike_hosts_are_not_embedded(self):
        for url in (
            "https://youtube.com.evil.example/watch?v=abc",
            "https://evil-youtube.com/watch?v=abc",
            "https://notvimeo.com/12345",
            "https://vimeo.com.evil.example/12345",
        ):
            with self.subTest(url=url):
                self.assertIsNone(get_video_embed(url))

    def test_non_http_schemes_are_not_embedded(self):
        for url in ("ftp://youtube.com/watch?v=abc", "javascript:alert(1)"):
            with self.subTest(url=url):
                self.assertIsNone(get_video_embed(url))

    def test_blank_or_empty_values_return_none(self):
        self.assertIsNone(get_video_embed(""))
        self.assertIsNone(get_video_embed(None))


class LessonVideoRenderTests(TestCase):
    def setUp(self):
        self.author = make_user("ada")
        self.course = make_course(self.author, title="Intro to Astronomy")

    def make_video_lesson(self, video_url):
        return make_lesson(self.course, video_url=video_url)

    def lesson_response(self, lesson):
        return self.client.get(
            reverse(
                "courses:lesson_detail", args=[self.course.slug, lesson.pk]
            )
        )

    def test_youtube_url_renders_iframe(self):
        lesson = self.make_video_lesson(
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        )

        response = self.lesson_response(lesson)

        self.assertContains(response, "<iframe")
        self.assertContains(
            response, 'src="https://www.youtube.com/embed/dQw4w9WgXcQ"'
        )
        self.assertNotContains(response, "Watch the video")

    def test_youtu_be_url_renders_iframe(self):
        lesson = self.make_video_lesson("https://youtu.be/dQw4w9WgXcQ")

        response = self.lesson_response(lesson)

        self.assertContains(response, "<iframe")
        self.assertContains(
            response, 'src="https://www.youtube.com/embed/dQw4w9WgXcQ"'
        )

    def test_vimeo_url_renders_iframe(self):
        lesson = self.make_video_lesson("https://vimeo.com/76979871")

        response = self.lesson_response(lesson)

        self.assertContains(response, "<iframe")
        self.assertContains(
            response, 'src="https://player.vimeo.com/video/76979871"'
        )

    def test_youtube_nocookie_url_renders_iframe(self):
        lesson = self.make_video_lesson(
            "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ"
        )

        response = self.lesson_response(lesson)

        self.assertContains(response, "<iframe")
        self.assertContains(
            response,
            'src="https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ"',
        )
        self.assertNotContains(response, "Watch the video")

    def test_player_vimeo_url_renders_iframe(self):
        lesson = self.make_video_lesson(
            "https://player.vimeo.com/video/76979871"
        )

        response = self.lesson_response(lesson)

        self.assertContains(response, "<iframe")
        self.assertContains(
            response, 'src="https://player.vimeo.com/video/76979871"'
        )
        self.assertNotContains(response, "Watch the video")

    def test_video_iframes_are_lazy_and_allow_fullscreen(self):
        lesson = self.make_video_lesson(
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        )

        response = self.lesson_response(lesson)

        self.assertContains(response, 'loading="lazy"')
        self.assertContains(response, "allowfullscreen")

    def test_arbitrary_url_renders_plain_link_without_iframe(self):
        lesson = self.make_video_lesson("https://evil.example/watch")

        response = self.lesson_response(lesson)

        self.assertNotContains(response, "<iframe")
        self.assertContains(response, 'href="https://evil.example/watch"')
        self.assertContains(response, 'target="_blank"')
        self.assertContains(response, 'rel="noopener noreferrer"')
        self.assertContains(response, "Watch the video")

    def test_lesson_without_video_renders_no_embed_or_link(self):
        lesson = self.make_video_lesson("")

        response = self.lesson_response(lesson)

        self.assertNotContains(response, "<iframe")
        self.assertNotContains(response, "Watch the video")
        self.assertContains(response, "Finding the North Star")


class CourseNavigationAndUrlTests(TestCase):
    def setUp(self):
        self.author = make_user("ada")
        self.course = make_course(self.author, title="Intro to Astronomy")

    def test_navigation_has_courses_link_for_anonymous_users(self):
        response = self.client.get(reverse("core:home"))

        self.assertContains(response, f'href="{reverse("courses:list")}"')
        self.assertContains(response, ">Courses</a>")

    def test_navigation_has_courses_link_for_logged_in_users(self):
        self.client.force_login(self.author)

        response = self.client.get(reverse("core:home"))

        self.assertContains(response, f'href="{reverse("courses:list")}"')
        self.assertContains(response, ">Courses</a>")

    def test_courses_nav_link_is_marked_active_on_courses_list(self):
        response = self.client.get(reverse("courses:list"))

        self.assertContains(
            response,
            f'class="nav-link is-active" href="{reverse("courses:list")}" aria-current="page">Courses</a>',
        )

    def test_courses_nav_link_is_marked_active_on_course_detail(self):
        response = self.client.get(self.course.get_absolute_url())

        self.assertContains(
            response,
            f'class="nav-link is-active" href="{reverse("courses:list")}" aria-current="page">Courses</a>',
        )

    def test_courses_nav_link_is_marked_active_on_course_create(self):
        self.client.force_login(self.author)

        response = self.client.get(reverse("courses:create"))

        self.assertContains(
            response,
            f'class="nav-link is-active" href="{reverse("courses:list")}" aria-current="page">Courses</a>',
        )

    def test_courses_nav_link_is_not_active_on_home(self):
        response = self.client.get(reverse("core:home"))

        self.assertNotContains(
            response,
            f'class="nav-link is-active" href="{reverse("courses:list")}"',
        )

    def test_legacy_placeholder_alias_resolves_to_courses_list(self):
        self.assertEqual(reverse("courses:placeholder"), reverse("courses:list"))
        self.assertEqual(reverse("courses:placeholder"), "/courses/")

        response = self.client.get(reverse("courses:placeholder"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "courses/course_list.html")
        self.assertContains(response, self.course.title)

    def test_expected_course_urls_resolve(self):
        lesson = make_lesson(self.course)

        self.assertEqual(reverse("courses:list"), "/courses/")
        self.assertEqual(reverse("courses:create"), "/courses/new/")
        self.assertEqual(
            reverse("courses:detail", args=[self.course.slug]),
            f"/courses/{self.course.slug}/",
        )
        self.assertEqual(
            reverse("courses:edit", args=[self.course.slug]),
            f"/courses/{self.course.slug}/edit/",
        )
        self.assertEqual(
            reverse("courses:delete", args=[self.course.slug]),
            f"/courses/{self.course.slug}/delete/",
        )
        self.assertEqual(
            reverse("courses:lesson_create", args=[self.course.slug]),
            f"/courses/{self.course.slug}/lessons/new/",
        )
        self.assertEqual(
            reverse("courses:lesson_detail", args=[self.course.slug, lesson.pk]),
            f"/courses/{self.course.slug}/lessons/{lesson.pk}/",
        )
        self.assertEqual(
            reverse("courses:lesson_edit", args=[self.course.slug, lesson.pk]),
            f"/courses/{self.course.slug}/lessons/{lesson.pk}/edit/",
        )
        self.assertEqual(
            reverse("courses:lesson_delete", args=[self.course.slug, lesson.pk]),
            f"/courses/{self.course.slug}/lessons/{lesson.pk}/delete/",
        )

    def test_required_templates_exist(self):
        for template_name in (
            "courses/course_list.html",
            "courses/course_detail.html",
            "courses/course_form.html",
            "courses/course_confirm_delete.html",
            "courses/lesson_detail.html",
            "courses/lesson_form.html",
            "courses/lesson_confirm_delete.html",
        ):
            with self.subTest(template=template_name):
                self.assertIsNotNone(get_template(template_name))
