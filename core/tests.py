import html
import os
import subprocess
import sys
from pathlib import Path

from django.conf import settings
from django.template.loader import render_to_string
from django.test import SimpleTestCase, override_settings
from django.urls import reverse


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
