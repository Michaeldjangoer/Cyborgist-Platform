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
