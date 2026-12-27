from django.test import SimpleTestCase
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
