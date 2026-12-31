import html
import os
import re
import subprocess
import sys
from datetime import datetime, timezone as dt_timezone
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.template.loader import render_to_string
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from courses.models import Course, Lesson
from feed.models import Comment, Like, Post
from notifications.models import Notification
from social.models import Follow


class LandingPageTests(SimpleTestCase):
    def test_landing_page_renders(self):
        response = self.client.get(reverse("core:home"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "core/landing.html")
        self.assertContains(response, "Cyborgist")

    def test_landing_page_lists_all_allowed_topics(self):
        response = self.client.get(reverse("core:home"))

        for topic in (
            "Art",
            "Science",
            "Technology",
            "Sports",
            "Philosophy",
            "Personal Development",
        ):
            self.assertContains(response, topic)

    def test_landing_page_mentions_forbidden_content(self):
        response = self.client.get(reverse("core:home"))

        self.assertContains(response, "Adult content")
        self.assertContains(response, "not allowed")

    def test_landing_page_links_to_sub_brands(self):
        response = self.client.get(reverse("core:home"))

        self.assertContains(response, reverse("core:carender"))
        self.assertContains(response, reverse("core:caromputer"))

    def test_landing_page_contains_both_sub_brand_names(self):
        response = self.client.get(reverse("core:home"))

        self.assertContains(response, "Carender")
        self.assertContains(response, "Caromputer")

    def test_landing_page_shows_two_sub_brand_cards_with_descriptions(self):
        response = self.client.get(reverse("core:home"))

        html = response.content.decode("utf-8")
        self.assertEqual(html.count('class="brand-card"'), 2)
        self.assertEqual(html.count('class="brand-link"'), 2)
        self.assertEqual(html.count(">Explore <span"), 2)
        self.assertContains(
            response,
            "A Cyborgist sub-brand. More details coming soon.",
            count=2,
        )

    def test_landing_page_card_links_point_to_sub_brand_pages(self):
        response = self.client.get(reverse("core:home"))

        self.assertContains(response, 'href="/carender/"')
        self.assertContains(response, 'href="/caromputer/"')


class AboutPageTests(SimpleTestCase):
    def test_about_page_renders_with_rules(self):
        response = self.client.get(reverse("core:about"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "core/about.html")
        self.assertContains(response, "Allowed content topics")
        self.assertContains(response, "Pornography and any sexual or nude imagery")
        for topic in ("Art", "Science", "Technology", "Sports", "Philosophy", "Personal Development"):
            self.assertContains(response, topic)


class SubBrandPageTests(SimpleTestCase):
    def test_carender_placeholder_page(self):
        response = self.client.get(reverse("core:carender"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "core/subbrand.html")
        self.assertContains(response, "Carender")
        self.assertContains(response, "sub-brand")

    def test_caromputer_placeholder_page(self):
        response = self.client.get(reverse("core:caromputer"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "core/subbrand.html")
        self.assertContains(response, "Caromputer")
        self.assertContains(response, "sub-brand")

    def test_carender_page_returns_200(self):
        response = self.client.get(reverse("core:carender"))

        self.assertEqual(response.status_code, 200)

    def test_caromputer_page_returns_200(self):
        response = self.client.get(reverse("core:caromputer"))

        self.assertEqual(response.status_code, 200)

    def test_carender_page_contains_brand_name(self):
        response = self.client.get(reverse("core:carender"))

        self.assertContains(response, '<h1 class="page-title">Carender</h1>')

    def test_caromputer_page_contains_brand_name(self):
        response = self.client.get(reverse("core:caromputer"))

        self.assertContains(response, '<h1 class="page-title">Caromputer</h1>')

    def test_carender_page_has_backed_by_footer_and_home_link(self):
        response = self.client.get(reverse("core:carender"))

        self.assertContains(response, "Backed by Cyborgist")
        self.assertContains(response, "Carender is a sub-brand of Cyborgist.")
        self.assertContains(
            response,
            '<a class="button button-secondary" href="/">Back to Cyborgist</a>',
            html=True,
        )

    def test_caromputer_page_has_backed_by_footer_and_home_link(self):
        response = self.client.get(reverse("core:caromputer"))

        self.assertContains(response, "Backed by Cyborgist")
        self.assertContains(response, "Caromputer is a sub-brand of Cyborgist.")
        self.assertContains(
            response,
            '<a class="button button-secondary" href="/">Back to Cyborgist</a>',
            html=True,
        )

    def test_sub_brand_pages_show_coming_soon_badge_and_one_liner(self):
        for name in ("carender", "caromputer"):
            with self.subTest(brand=name):
                response = self.client.get(reverse(f"core:{name}"))

                self.assertContains(response, "Coming soon")
                self.assertContains(
                    response,
                    "A Cyborgist sub-brand. More details coming soon.",
                )
                self.assertContains(response, "Backed by Cyborgist")


class SupportPageTests(SimpleTestCase):
    INTRO = (
        "Cyborgist is a free, modular platform for learning and sharing in "
        "Art, Science, Technology, Sports, Philosophy, and Personal "
        "Development. Payments aren't enabled yet — everything you can do "
        "today is free."
    )

    def setUp(self):
        self.url = reverse("core:support")
        self.response = self.client.get(self.url)
        self.page = html.unescape(self.response.content.decode("utf-8"))

    def test_support_page_renders_for_anonymous_users_at_support_url(self):
        self.assertEqual(self.url, "/support/")
        self.assertEqual(self.response.status_code, 200)
        self.assertTemplateUsed(self.response, "core/support.html")

    def test_support_page_has_heading_and_intro(self):
        self.assertIn(
            '<h1 class="page-title">Support Cyborgist</h1>',
            self.page,
        )
        self.assertIn(self.INTRO, self.page)

    def test_support_page_contains_all_three_tiers_and_descriptions(self):
        self.assertIn(">Free<", self.page)
        self.assertIn(">Supporter<", self.page)
        self.assertIn(">Instructor<", self.page)
        self.assertEqual(self.page.count('class="support-tier-card"'), 3)
        self.assertIn(
            "Everything you can do today: post, follow, comment, like, and "
            "create courses.",
            self.page,
        )
        self.assertIn("Help keep Cyborgist running. Pricing TBD.", self.page)
        self.assertIn("Extra tools for course creators. Pricing TBD.", self.page)

    def test_support_page_marks_free_tier_current_without_a_button(self):
        self.assertIn("Current tier", self.page)
        self.assertIn("You're on this tier", self.page)
        free_card = self.page.split('class="support-tier-card"', 1)[1].split(
            "</article>", 1
        )[0]
        self.assertNotIn("<button", free_card)

    def test_support_page_has_two_disabled_coming_soon_buttons(self):
        self.assertIn("coming soon", self.page.lower())
        self.assertEqual(
            self.page.count(
                'class="button button-secondary support-tier-button" '
                'type="button" disabled>Coming soon</button>'
            ),
            2,
        )

    def test_support_page_has_no_payment_form_or_payment_sdk_references(self):
        lowered = self.page.lower()
        self.assertNotIn("<form", lowered)
        for term in ("stripe", "paypal", "braintree", "square", "checkout"):
            with self.subTest(term=term):
                self.assertNotIn(term, lowered)

    def test_support_page_contains_faq_questions_and_answers(self):
        for text in (
            "Why isn't payment enabled yet?",
            "We're finishing the core platform first. Payments will be added "
            "in a future phase.",
            "Will there be a free tier?",
            "Yes. Everything you can do today will remain free.",
            "When will payment be available?",
            "Not scheduled yet. Follow the project for updates.",
        ):
            with self.subTest(text=text):
                self.assertIn(text, self.page)
        self.assertEqual(self.page.count("<details"), 3)

    def test_support_page_contains_bottom_free_access_note(self):
        self.assertIn(
            "All content on Cyborgist is free to access during the current "
            "phase.",
            self.page,
        )

    def test_footer_support_link_is_active_on_support_page(self):
        self.assertEqual(self.page.count('href="/support/"'), 1)
        self.assertIn(
            '<a class="is-active" aria-current="page" '
            'href="/support/">Support Cyborgist</a>',
            self.page,
        )

    def test_footer_support_link_is_present_and_inactive_on_other_pages(self):
        response = self.client.get(reverse("core:home"))
        page = html.unescape(response.content.decode("utf-8"))

        self.assertIn(
            '<a href="/support/">Support Cyborgist</a>',
            page,
        )
        self.assertNotIn(
            'class="is-active" aria-current="page" href="/support/"',
            page,
        )

    def test_landing_page_has_footer_support_cta(self):
        response = self.client.get(reverse("core:home"))
        page = html.unescape(response.content.decode("utf-8"))

        self.assertEqual(page.count('href="/support/"'), 2)
        self.assertIn('class="landing-support"', page)
        self.assertIn(
            '<a href="/support/">Support Cyborgist '
            '<span aria-hidden="true">→</span></a>',
            page,
        )

    def test_main_navigation_does_not_include_support_link(self):
        nav = self.page.split('<nav class="site-nav"', 1)[1].split(
            "</nav>", 1
        )[0]

        self.assertNotIn("/support/", nav)
        self.assertNotIn("Support Cyborgist", nav)


class ErrorPageTests(SimpleTestCase):
    @override_settings(DEBUG=False, ALLOWED_HOSTS=["testserver"])
    def test_custom_404_page_returns_404_with_friendly_content_and_home_link(self):
        response = self.client.get("/this-page-does-not-exist/")

        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, "404.html")
        self.assertContains(response, "Page not found", status_code=404)
        self.assertContains(
            response,
            '<a class="button button-primary" href="/">Back to home</a>',
            html=True,
            status_code=404,
        )

    def test_custom_500_template_renders_friendly_content_and_home_link(self):
        html = render_to_string("500.html")

        self.assertIn("Something went wrong", html)
        self.assertIn(
            '<a class="button button-primary" href="/">Back to home</a>', html
        )


class DeployCheckTests(SimpleTestCase):
    def test_deploy_check_is_clean_with_debug_false(self):
        env = os.environ.copy()
        env["DJANGO_DEBUG"] = "False"
        env["DJANGO_SECRET_KEY"] = (
            "deploy-check-only-secret-0123456789-"
            "abcdefghijklmnopqrstuvwxyz-ABCDEFGHIJKLMNOPQRSTUVWXYZ"
        )
        env.pop("RENDER_EXTERNAL_HOSTNAME", None)

        result = subprocess.run(
            [
                sys.executable,
                str(Path(settings.BASE_DIR) / "manage.py"),
                "check",
                "--deploy",
            ],
            cwd=settings.BASE_DIR,
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
        )

        output = result.stdout + result.stderr
        self.assertEqual(result.returncode, 0, output)
        self.assertIn("System check identified no issues", output)


# ---------------------------------------------------------------------------
# Phase C11: UI/UX polish regression tests
# ---------------------------------------------------------------------------

BASE_DIR = Path(settings.BASE_DIR)
CSS_PATH = BASE_DIR / "static" / "css" / "main.css"
NAV_JS_PATH = BASE_DIR / "static" / "js" / "nav.js"
IGNORED_TEMPLATE_PARTS = {
    ".venv",
    "staticfiles",
    ".chrome-audit",
    "node_modules",
    ".git",
}


def _make_user(username, **extra):
    return get_user_model().objects.create_user(
        username=username,
        email=f"{username}@example.com",
        password="C11-test-pass-42!",
        **extra,
    )


def _template_files():
    for path in BASE_DIR.rglob("*.html"):
        if any(part in IGNORED_TEMPLATE_PARTS for part in path.parts):
            continue
        yield path


def _css_block(css, selector):
    match = re.search(
        r"(?<![\w-])" + re.escape(selector) + r"\s*\{([^}]*)\}",
        css,
    )
    if not match:
        raise AssertionError(f"CSS rule not found: {selector}")
    return match.group(1)


def _luminance(hex_color):
    hex_color = hex_color.lstrip("#")
    channels = [int(hex_color[i : i + 2], 16) / 255 for i in (0, 2, 4)]

    def linear(value):
        if value <= 0.04045:
            return value / 12.92
        return ((value + 0.055) / 1.055) ** 2.4

    red, green, blue = (linear(value) for value in channels)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def _contrast_ratio(foreground, background):
    first, second = _luminance(foreground), _luminance(background)
    lighter, darker = max(first, second), min(first, second)
    return (lighter + 0.05) / (darker + 0.05)


class C11AccessibilityTests(TestCase):
    def test_public_pages_have_skip_link_and_main_landmark(self):
        url_names = (
            "core:home",
            "core:about",
            "core:support",
            "feed:list",
            "courses:list",
            "search:home",
            "accounts:login",
            "accounts:signup",
        )
        for name in url_names:
            with self.subTest(page=name):
                response = self.client.get(reverse(name))
                self.assertEqual(response.status_code, 200)
                page = response.content.decode("utf-8")
                self.assertRegex(
                    page,
                    r'<body id="top">\s*'
                    r'<a href="#main-content" class="skip-link">'
                    r"Skip to content</a>",
                )
                self.assertIn('<main id="main-content">', page)
                self.assertEqual(page.count("<main"), 1)

    def test_public_pages_have_single_h1_and_main_landmark(self):
        url_names = (
            "core:home",
            "core:about",
            "core:support",
            "core:carender",
            "core:caromputer",
            "feed:list",
            "courses:list",
            "search:home",
            "accounts:login",
            "accounts:signup",
        )
        for name in url_names:
            with self.subTest(page=name):
                response = self.client.get(reverse(name))
                self.assertEqual(response.status_code, 200)
                page = response.content.decode("utf-8")
                self.assertEqual(page.count("<h1"), 1)
                self.assertEqual(page.count("</main>"), 1)

    def test_authenticated_pages_return_200_and_have_single_h1(self):
        teacher = _make_user("teacher", is_instructor=True)
        other = _make_user("other")
        post = Post.objects.create(author=teacher, body="Smoke test post")
        comment = Comment.objects.create(
            post=post, author=teacher, body="Smoke test comment"
        )
        course = Course.objects.create(
            title="Smoke Course",
            description="Smoke course description",
            created_by=teacher,
            is_published=True,
        )
        lesson = Lesson.objects.create(
            course=course, title="Smoke Lesson", body="Lesson body"
        )
        Notification.objects.create(
            recipient=teacher,
            actor=other,
            verb=Notification.VERB_FOLLOW,
            target_url=reverse("accounts:profile_public", args=[teacher.username]),
            message="other followed you",
        )
        Follow.objects.create(follower=other, following=teacher)
        self.client.force_login(teacher)

        urls = (
            reverse("feed:following"),
            reverse("feed:create"),
            reverse("feed:detail", args=[post.pk]),
            reverse("feed:comment_edit", args=[post.pk, comment.pk]),
            reverse("courses:list"),
            reverse("courses:create"),
            reverse("courses:detail", args=[course.slug]),
            reverse("courses:edit", args=[course.slug]),
            reverse("courses:lesson_create", args=[course.slug]),
            reverse("courses:lesson_detail", args=[course.slug, lesson.pk]),
            reverse("courses:lesson_edit", args=[course.slug, lesson.pk]),
            reverse("courses:dashboard"),
            reverse("accounts:profile"),
            reverse("accounts:profile_edit"),
            reverse("accounts:profile_public", args=[other.username]),
            reverse("social:followers_list", args=[teacher.username]),
            reverse("social:following_list", args=[teacher.username]),
            reverse("notifications:list"),
        )
        for url in urls:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                page = response.content.decode("utf-8")
                self.assertEqual(page.count("<h1"), 1)
                self.assertEqual(page.count("<main"), 1)
                self.assertEqual(page.count("</main>"), 1)

        response = self.client.get(reverse("courses:become_instructor"))
        self.assertEqual(response.status_code, 302)

    def test_icon_only_controls_have_accessible_names(self):
        author = _make_user("ada")
        viewer = _make_user("viewer")
        Post.objects.create(author=author, body="A post with controls")
        self.client.force_login(viewer)

        feed_page = self.client.get(reverse("feed:list")).content.decode("utf-8")
        self.assertIn('aria-label="Like post by ada"', feed_page)
        self.assertIn('aria-label="Cyborgist home"', feed_page)
        self.assertIn('aria-label="Open navigation menu"', feed_page)

        profile_page = self.client.get(
            reverse("accounts:profile_public", args=["ada"])
        ).content.decode("utf-8")
        self.assertIn('aria-label="Follow ada"', profile_page)

    def test_form_fields_have_labels_and_matching_help_and_error_ids(self):
        response = self.client.post(
            reverse("accounts:signup"),
            {
                "username": "",
                "email": "bad",
                "password1": "x",
                "password2": "y",
            },
        )
        self.assertEqual(response.status_code, 200)
        page = response.content.decode("utf-8")
        self.assertIn('for="id_email"', page)
        self.assertIn('id="id_email_helptext"', page)
        self.assertIn('id="id_email_error"', page)
        self.assertIn(
            'aria-describedby="id_email_helptext id_email_error"', page
        )
        self.assertIn('for="id_username"', page)
        self.assertIn('id="id_username_error"', page)
        self.assertIn(
            'aria-describedby="id_username_helptext id_username_error"', page
        )

    def test_search_form_error_has_matching_alert_id(self):
        response = self.client.get(reverse("search:home"), {"q": "x" * 101})
        self.assertEqual(response.status_code, 200)
        page = response.content.decode("utf-8")
        self.assertIn('role="alert"', page)
        self.assertIn('id="id_q_error"', page)
        self.assertIn('aria-describedby="id_q_error"', page)
        self.assertIn('aria-invalid="true"', page)
        self.assertIn("Search query must be 100 characters or fewer.", page)

    def test_templates_define_alt_text_for_every_image(self):
        image_tags = 0
        for path in _template_files():
            text = path.read_text(encoding="utf-8")
            for tag in re.findall(r"<img\b[^>]*>", text, flags=re.S):
                image_tags += 1
                self.assertIn("alt=", tag, f"{path}: {tag}")
        self.assertGreater(image_tags, 0)

    def test_templates_give_every_button_visible_text_or_aria_label(self):
        button_pattern = re.compile(r"<button\b([^>]*)>(.*?)</button>", re.S)
        buttons = 0
        for path in _template_files():
            text = path.read_text(encoding="utf-8")
            for attrs, inner in button_pattern.findall(text):
                buttons += 1
                visible = re.sub(r"<[^>]+>", "", inner)
                visible = " ".join(visible.split())
                if not visible:
                    self.assertIn(
                        "aria-label=", attrs, f"{path}: {attrs}"
                    )
        self.assertGreater(buttons, 0)


class C11VisualConsistencyTests(TestCase):
    def test_feed_tabs_mark_only_the_active_tab(self):
        author = _make_user("ada")
        viewer = _make_user("viewer")
        Post.objects.create(author=author, body="Tab post")
        self.client.force_login(viewer)

        feed_page = self.client.get(reverse("feed:list")).content.decode("utf-8")
        self.assertIn(
            '<a class="feed-tab is-active" href="/feed/" '
            'aria-current="page">All</a>',
            feed_page,
        )
        self.assertIn(
            '<a class="feed-tab" href="/feed/following/">Following</a>',
            feed_page,
        )

        following_page = self.client.get(
            reverse("feed:following")
        ).content.decode("utf-8")
        self.assertIn(
            '<a class="feed-tab" href="/feed/">All</a>',
            following_page,
        )
        self.assertIn(
            '<a class="feed-tab is-active" href="/feed/following/" '
            'aria-current="page">Following</a>',
            following_page,
        )

    def test_search_results_announce_query_and_escape_it(self):
        author = _make_user("ada")
        Post.objects.create(author=author, body="Quantum garden notes")

        response = self.client.get(reverse("search:home"), {"q": "quantum"})
        self.assertEqual(response.status_code, 200)
        page = html.unescape(response.content.decode("utf-8"))
        self.assertIn(
            '<p class="search-query-summary" role="status">'
            "Results for 'quantum'</p>",
            page,
        )

        empty_page = self.client.get(reverse("search:home")).content.decode(
            "utf-8"
        )
        self.assertNotIn("Results for", empty_page)
        self.assertIn("Search for posts, courses, or people.", empty_page)

        unsafe = self.client.get(
            reverse("search:home"), {"q": "<script>alert(1)</script>"}
        ).content.decode("utf-8")
        self.assertIn(
            "Results for '&lt;script&gt;alert(1)&lt;/script&gt;'", unsafe
        )
        self.assertNotIn("<script>alert(1)</script>", unsafe)

    def test_empty_states_use_the_shared_component(self):
        feed_page = self.client.get(reverse("feed:list")).content.decode(
            "utf-8"
        )
        self.assertIn('<div class="empty-state">', feed_page)
        self.assertIn(
            '<p class="empty-text">No posts yet. Be the first to post.</p>',
            feed_page,
        )

        courses_page = self.client.get(reverse("courses:list")).content.decode(
            "utf-8"
        )
        self.assertIn('<div class="empty-state">', courses_page)
        self.assertIn(
            '<p class="empty-text">No courses yet. Be the first to create one.</p>',
            courses_page,
        )

        search_page = self.client.get(
            reverse("search:home"), {"q": "missing"}
        ).content.decode("utf-8")
        self.assertIn('<div class="empty-state">', search_page)
        self.assertIn(
            "<p class=\"empty-text\">No results for 'missing'. "
            "Try a different search.</p>",
            search_page,
        )

        author = _make_user("ada")
        post = Post.objects.create(author=author, body="Quantum garden notes")
        detail_page = self.client.get(
            reverse("feed:detail", args=[post.pk])
        ).content.decode("utf-8")
        self.assertIn('<div class="empty-state empty-state-compact">', detail_page)
        self.assertIn("No comments yet.", detail_page)

        all_results = self.client.get(
            reverse("search:home"), {"q": "quantum"}
        ).content.decode("utf-8")
        self.assertGreaterEqual(
            all_results.count("empty-state empty-state-compact"), 2
        )
        self.assertIn("No matching courses.", all_results)
        self.assertIn("No matching users.", all_results)

    def test_long_pages_include_html_back_to_top_anchor(self):
        author = _make_user("ada")
        viewer = _make_user("viewer")
        Post.objects.create(author=author, body="Back to top post")
        Follow.objects.create(follower=viewer, following=author)
        Course.objects.create(
            title="Back to top course",
            description="Course description",
            created_by=author,
            is_published=True,
        )
        self.client.force_login(viewer)

        pages = (
            reverse("feed:list"),
            reverse("feed:following"),
            reverse("courses:list"),
        )
        for url in pages:
            with self.subTest(url=url):
                page = self.client.get(url).content.decode("utf-8")
                self.assertIn('<body id="top">', page)
                self.assertIn(
                    '<p class="back-to-top"><a href="#top">Back to top</a></p>',
                    page,
                )

        search_page = self.client.get(
            reverse("search:home"), {"q": "Back to top"}
        ).content.decode("utf-8")
        self.assertIn(
            '<p class="back-to-top"><a href="#top">Back to top</a></p>',
            search_page,
        )

    def test_pagination_uses_nav_landmark_and_disabled_states(self):
        author = _make_user("ada")
        for index in range(21):
            Post.objects.create(author=author, body=f"Post number {index}")

        first_page = self.client.get(reverse("feed:list")).content.decode(
            "utf-8"
        )
        self.assertEqual(first_page.count('class="post-card"'), 20)
        self.assertIn(
            '<nav class="pagination" aria-label="Feed pages">', first_page
        )
        self.assertIn(
            '<span class="pagination-link is-disabled">Previous</span>',
            first_page,
        )
        self.assertIn(
            '<a class="pagination-link" href="?page=2">Next</a>', first_page
        )
        self.assertIn(
            '<span class="pagination-status">Page 1 of 2</span>', first_page
        )

        second_page = self.client.get(
            reverse("feed:list"), {"page": 2}
        ).content.decode("utf-8")
        self.assertEqual(second_page.count('class="post-card"'), 1)
        self.assertIn(
            '<a class="pagination-link" href="?page=1">Previous</a>',
            second_page,
        )
        self.assertIn(
            '<span class="pagination-link is-disabled">Next</span>',
            second_page,
        )
        self.assertIn(
            '<span class="pagination-status">Page 2 of 2</span>', second_page
        )

    def test_dates_use_consistent_month_day_year_format(self):
        author = _make_user("ada", is_instructor=True)
        other = _make_user("other")
        post = Post.objects.create(author=author, body="Dated post")
        comment = Comment.objects.create(
            post=post, author=author, body="Dated comment"
        )
        course = Course.objects.create(
            title="Dated Course",
            description="Dated course description",
            created_by=author,
            is_published=True,
        )
        notification = Notification.objects.create(
            recipient=author,
            actor=other,
            verb=Notification.VERB_FOLLOW,
            target_url=reverse("accounts:profile_public", args=[author.username]),
            message="other followed you",
        )
        stamp = datetime(2025, 12, 31, 12, 0, tzinfo=dt_timezone.utc)
        Post.objects.filter(pk=post.pk).update(created_at=stamp, updated_at=stamp)
        Comment.objects.filter(pk=comment.pk).update(
            created_at=stamp, updated_at=stamp
        )
        Course.objects.filter(pk=course.pk).update(
            created_at=stamp, updated_at=stamp
        )
        Notification.objects.filter(pk=notification.pk).update(created_at=stamp)
        expected = (
            'datetime="2025-12-31T12:00:00+00:00">December 31, 2025</time>'
        )

        feed_page = self.client.get(reverse("feed:list")).content.decode(
            "utf-8"
        )
        self.assertIn(f'<time class="post-date" {expected}', feed_page)

        detail_page = self.client.get(
            reverse("feed:detail", args=[post.pk])
        ).content.decode("utf-8")
        self.assertIn(f'<time class="comment-date" {expected}', detail_page)

        courses_page = self.client.get(reverse("courses:list")).content.decode(
            "utf-8"
        )
        self.assertIn(f'<time class="course-date" {expected}', courses_page)

        search_page = self.client.get(
            reverse("search:home"), {"q": "Dated"}
        ).content.decode("utf-8")
        self.assertIn(f'<time class="course-date" {expected}', search_page)

        self.client.force_login(author)
        notifications_page = self.client.get(
            reverse("notifications:list")
        ).content.decode("utf-8")
        self.assertIn(
            f'<time class="notification-date" {expected}',
            notifications_page,
        )

        dashboard_page = self.client.get(
            reverse("courses:dashboard")
        ).content.decode("utf-8")
        self.assertIn(
            'Updated <time datetime="2025-12-31T12:00:00+00:00">'
            "December 31, 2025</time>",
            dashboard_page,
        )

    def test_templates_do_not_use_relative_time_filters(self):
        for path in _template_files():
            text = path.read_text(encoding="utf-8")
            for token in ("timesince", "timeuntil", "naturaltime"):
                self.assertNotIn(token, text, str(path))


class C11CssAndScriptTests(SimpleTestCase):
    def test_skip_link_focus_visible_and_contrast_styles_exist(self):
        css = CSS_PATH.read_text(encoding="utf-8")
        skip_rule = _css_block(css, ".skip-link")
        self.assertIn("position: absolute", skip_rule)
        self.assertIn("top: -100%", skip_rule)
        self.assertRegex(
            css,
            r"\.skip-link:focus,\s*\.skip-link:focus-visible\s*\{[^}]*"
            r"top:\s*1rem",
        )
        focus_rule = _css_block(css, ":focus-visible")
        self.assertIn("outline: 2px solid var(--accent)", focus_rule)
        self.assertIn("outline-offset: 2px", focus_rule)
        self.assertNotIn("outline: none", css)
        self.assertNotIn("outline: 0", css)

    def test_light_background_text_variables_meet_wcag_aa_contrast(self):
        css = CSS_PATH.read_text(encoding="utf-8")
        variables = dict(
            re.findall(r"--([a-z0-9-]+):\s*(#[0-9a-fA-F]{6})\s*;", css)
        )
        pairs = (
            ("ink-faint", "bg"),
            ("ink-faint", "bg-alt"),
            ("ink-faint", "surface"),
            ("ink-soft", "bg"),
            ("ink-soft", "surface"),
            ("accent-strong", "bg"),
            ("accent", "surface"),
            ("light", "dark"),
            ("accent-bright", "dark"),
        )
        for foreground, background in pairs:
            with self.subTest(
                foreground=foreground, background=background
            ):
                ratio = _contrast_ratio(
                    variables[foreground], variables[background]
                )
                self.assertGreaterEqual(ratio, 4.5)

    def test_key_controls_meet_44px_touch_target_styles(self):
        css = CSS_PATH.read_text(encoding="utf-8")
        for selector in (
            ".button",
            ".button-small",
            ".nav-link",
            ".nav-toggle",
            ".pagination-link",
            ".dashboard-delete-link",
            ".feed-tab",
            ".search-tab",
            ".back-to-top a",
            ".form-alt a",
            ".comment-login-hint a",
        ):
            with self.subTest(selector=selector):
                block = _css_block(css, selector)
                self.assertIn("min-height: 44px", block)
        for selector in (".nav-link", ".nav-toggle"):
            with self.subTest(selector=selector, dimension="width"):
                block = _css_block(css, selector)
                self.assertIn("min-width: 44px", block)

    def test_mobile_nav_collapses_with_js_and_wraps_without_it(self):
        css = CSS_PATH.read_text(encoding="utf-8")
        self.assertIn("@media (max-width: 680px)", css)
        self.assertRegex(
            _css_block(css, ".site-nav"), r"display:\s*flex"
        )
        self.assertIn("flex-wrap: wrap", _css_block(css, ".site-nav"))
        self.assertRegex(
            _css_block(css, ".nav-toggle"), r"display:\s*none"
        )
        self.assertRegex(
            _css_block(css, ".js .nav-toggle"), r"display:\s*inline-flex"
        )
        self.assertRegex(
            _css_block(css, ".js .site-nav"), r"display:\s*none"
        )
        self.assertRegex(
            _css_block(css, ".js .site-nav.is-open"), r"display:\s*flex"
        )

    def test_mobile_nav_script_is_vanilla_and_syncs_aria_state(self):
        self.assertTrue(NAV_JS_PATH.exists())
        script = NAV_JS_PATH.read_text(encoding="utf-8")
        self.assertIn('"use strict"', script)
        self.assertIn("addEventListener", script)
        self.assertIn("aria-expanded", script)
        self.assertIn("aria-label", script)
        self.assertIn("Escape", script)
        self.assertIn('"is-open"', script)
        self.assertNotIn("fetch(", script)
        self.assertNotIn("XMLHttpRequest", script)
        self.assertNotIn("import ", script)

        page = self.client.get(reverse("core:home")).content.decode("utf-8")
        self.assertIn('class="nav-toggle"', page)
        self.assertIn('type="button"', page)
        self.assertIn('aria-expanded="false"', page)
        self.assertIn('aria-controls="site-nav"', page)
        self.assertIn('id="site-nav"', page)
        self.assertIn("static/js/nav.js", page)
        self.assertIn('classList.add("js")', page)

    def test_stylesheet_is_documented_organized_and_self_contained(self):
        css = CSS_PATH.read_text(encoding="utf-8")
        for heading in (
            "01. Base",
            "02. Components",
            "03. Pages",
            "04. Responsive",
        ):
            self.assertIn(heading, css)
        self.assertIn("/* Base", css)
        self.assertIn("/* Responsive", css)
        self.assertNotIn("@import", css)
        self.assertNotIn("http://", css)
        self.assertNotIn("https://", css)

        reduced_motion = css.index("@media (prefers-reduced-motion: reduce)")
        self.assertNotIn("!important", css[:reduced_motion])
        self.assertLessEqual(css.count("!important"), 2)

    def test_removed_legacy_empty_state_classes_are_gone(self):
        css = CSS_PATH.read_text(encoding="utf-8")
        self.assertNotIn(".comments-empty", css)
        self.assertNotIn(".search-section-empty", css)
        for path in _template_files():
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("comments-empty", text, str(path))
            self.assertNotIn("search-section-empty", text, str(path))


class C11BehaviorUnchangedTests(TestCase):
    def test_core_member_interactions_still_work(self):
        author = _make_user("ada")
        member = _make_user("bob")
        post = Post.objects.create(author=author, body="Interaction post")
        self.client.force_login(member)

        response = self.client.post(
            reverse("social:follow_toggle", args=["ada"])
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            Follow.objects.filter(follower=member, following=author).exists()
        )
        self.assertTrue(
            Notification.objects.filter(
                recipient=author,
                actor=member,
                verb=Notification.VERB_FOLLOW,
            ).exists()
        )

        response = self.client.post(
            reverse("feed:like_toggle", args=[post.pk]),
            {"next": reverse("feed:list")},
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            Like.objects.filter(post=post, user=member).exists()
        )
        self.assertTrue(
            Notification.objects.filter(
                recipient=author,
                actor=member,
                verb=Notification.VERB_LIKE,
            ).exists()
        )

        response = self.client.post(
            reverse("feed:comment_create", args=[post.pk]),
            {"body": "A new comment"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            Comment.objects.filter(post=post, author=member).exists()
        )
        self.assertTrue(
            Notification.objects.filter(
                recipient=author,
                actor=member,
                verb=Notification.VERB_COMMENT,
            ).exists()
        )

        for url in (
            reverse("feed:list"),
            reverse("feed:following"),
            reverse("feed:detail", args=[post.pk]),
            reverse("courses:list"),
            reverse("search:home"),
        ):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)
