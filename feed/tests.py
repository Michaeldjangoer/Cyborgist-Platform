from django.test import SimpleTestCase
from django.urls import reverse


class FeedPlaceholderTests(SimpleTestCase):
    def test_feed_placeholder_page_renders(self):
        response = self.client.get(reverse("feed:placeholder"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "feed/placeholder.html")
        self.assertContains(response, "Feed")
        self.assertContains(response, "Phase C2")
