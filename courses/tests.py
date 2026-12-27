from django.test import SimpleTestCase
from django.urls import reverse


class CoursesPlaceholderTests(SimpleTestCase):
    def test_courses_placeholder_page_renders(self):
        response = self.client.get(reverse("courses:placeholder"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "courses/placeholder.html")
        self.assertContains(response, "Courses")
        self.assertContains(response, "Phase C3")
