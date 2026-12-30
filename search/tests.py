from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from courses.models import Course
from feed.models import Comment, Post
from social.models import Follow

User = get_user_model()


def make_user(username, bio=""):
    """Create a user and optionally fill in their profile bio."""
    user = User.objects.create_user(
        username=username, email=f"{username}@example.com"
    )
    if bio:
        user.profile.bio = bio
        user.profile.save(update_fields=["bio"])
    return user


def make_post(author, body="A post about science.", **extra):
    data = {"author": author, "body": body}
    data.update(extra)
    return Post.objects.create(**data)


def make_course(
    author,
    title="A Course",
    description="A course description.",
    is_published=True,
    **extra,
):
    data = {
        "created_by": author,
        "title": title,
        "description": description,
        "is_published": is_published,
    }
    data.update(extra)
    return Course.objects.create(**data)


class SearchQueryParsingTests(TestCase):
    def setUp(self):
        self.author = make_user("ada")
        self.post = make_post(self.author, body="Quantum circuits in art.")
        self.url = reverse("search:home")

    def test_empty_query_shows_hint_and_no_results(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "search/search.html")
        self.assertContains(response, "Search for posts, courses, or people.")
        self.assertFalse(response.context["has_query"])
        self.assertEqual(response.context["posts"], [])
        self.assertNotContains(response, "Quantum circuits in art.")

    def test_whitespace_only_query_is_treated_as_empty(self):
        for search_type in ("all", "posts", "courses", "users"):
            with self.subTest(search_type=search_type):
                response = self.client.get(
                    self.url, {"q": "   ", "type": search_type}
                )

                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.context["q"], "")
                self.assertEqual(response.context["active_type"], search_type)
                self.assertFalse(response.context["has_query"])
                self.assertContains(
                    response, "Search for posts, courses, or people."
                )
                self.assertEqual(response.context["posts"], [])
                self.assertEqual(response.context["courses"], [])
                self.assertEqual(response.context["users"], [])

    def test_search_form_is_prefilled_and_preserves_active_tab(self):
        response = self.client.get(
            self.url, {"q": "quantum", "type": "posts"}
        )

        self.assertEqual(response.context["search_form"]["q"].value(), "quantum")
        self.assertContains(response, 'name="q"')
        self.assertContains(response, 'value="quantum"')
        self.assertContains(response, 'name="type" value="posts"')
        self.assertContains(response, 'type="submit"')
        self.assertContains(
            response,
            'class="search-tab is-active" href="?q=quantum&amp;type=posts" aria-current="page">Posts</a>',
        )

    def test_query_longer_than_100_characters_is_rejected_with_error(self):
        query = "x" * 101
        make_post(self.author, body=f"prefix {query} suffix")

        response = self.client.get(self.url, {"q": query})

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response, "Search query must be 100 characters or fewer."
        )
        self.assertIn("q", response.context["form"].errors)
        self.assertTrue(response.context["query_error"])
        self.assertFalse(response.context["has_query"])
        self.assertEqual(response.context["posts"], [])

    def test_exactly_100_character_query_is_accepted(self):
        query = "a" * 100
        make_post(self.author, body=f"prefix {query} suffix")

        response = self.client.get(self.url, {"q": query})

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["has_query"])
        self.assertEqual(response.context["post_count"], 1)
        self.assertContains(response, query)

    def test_invalid_type_falls_back_to_all(self):
        response = self.client.get(
            self.url, {"q": "quantum", "type": "not-a-type"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["active_type"], "all")
        self.assertContains(
            response,
            'class="search-tab is-active" href="?q=quantum&amp;type=all" aria-current="page">All</a>',
        )
        self.assertContains(response, "Quantum circuits in art.")

    def test_missing_type_defaults_to_all(self):
        response = self.client.get(self.url, {"q": "quantum"})

        self.assertEqual(response.context["active_type"], "all")
        self.assertContains(response, "Quantum circuits in art.")
        self.assertNotContains(response, 'class="pagination"')

    def test_post_request_returns_405(self):
        response = self.client.post(self.url, {"q": "quantum"})

        self.assertEqual(response.status_code, 405)


class PostSearchTests(TestCase):
    def setUp(self):
        self.author = make_user("ada")
        self.url = reverse("search:home")

    def test_matches_post_body_case_insensitively(self):
        post = make_post(self.author, body="Quantum Circuits in Modern Art.")

        response = self.client.get(self.url, {"q": "QUANTUM circuits"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context["posts"]), [post])
        self.assertContains(response, "Quantum Circuits in Modern Art.")
        self.assertContains(response, 'class="post-card"')

    def test_no_match_shows_empty_state(self):
        make_post(self.author, body="A post about biology.")

        response = self.client.get(self.url, {"q": "missing"})

        self.assertContains(
            response, "No results for 'missing'. Try a different search."
        )
        self.assertEqual(response.context["posts"], [])
        self.assertEqual(response.context["post_count"], 0)

    def test_results_are_ordered_newest_first(self):
        older = make_post(self.author, body="needle older post")
        newer = make_post(self.author, body="needle newer post")
        base = timezone.now()
        Post.objects.filter(pk=older.pk).update(
            created_at=base - timedelta(hours=1)
        )
        Post.objects.filter(pk=newer.pk).update(created_at=base)

        response = self.client.get(self.url, {"q": "needle"})

        self.assertEqual(list(response.context["posts"]), [newer, older])

    def test_post_results_are_paginated_twenty_per_page(self):
        for index in range(25):
            make_post(self.author, body=f"needle post number {index}")

        first_page = self.client.get(
            self.url, {"q": "needle", "type": "posts"}
        )
        second_page = self.client.get(
            self.url, {"q": "needle", "type": "posts", "page": 2}
        )

        self.assertEqual(len(first_page.context["posts"]), 20)
        self.assertEqual(len(second_page.context["posts"]), 5)
        self.assertEqual(second_page.context["page_obj"].number, 2)
        self.assertEqual(first_page.context["post_count"], 25)

    def test_anonymous_visitors_can_search_posts(self):
        post = make_post(self.author, body="Public needle post.")

        response = self.client.get(self.url, {"q": "needle"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context["posts"]), [post])

    def test_comment_bodies_are_not_searched(self):
        post = make_post(self.author, body="Ordinary post body.")
        Comment.objects.create(
            post=post, author=self.author, body="needle comment body"
        )

        response = self.client.get(self.url, {"q": "needle"})

        self.assertEqual(response.context["posts"], [])
        self.assertNotContains(response, "needle comment body")


class CourseSearchTests(TestCase):
    def setUp(self):
        self.author = make_user("ada")
        self.url = reverse("search:home")

    def test_matches_course_title_case_insensitively(self):
        course = make_course(self.author, title="Astronomy Basics")

        response = self.client.get(
            self.url, {"q": "ASTRONOMY", "type": "courses"}
        )

        self.assertEqual(list(response.context["courses"]), [course])
        self.assertContains(response, "Astronomy Basics")
        self.assertContains(response, 'class="course-card"')

    def test_matches_course_description(self):
        course = make_course(
            self.author, title="Sky Course", description="Stars and planets."
        )

        response = self.client.get(
            self.url, {"q": "planets", "type": "courses"}
        )

        self.assertEqual(list(response.context["courses"]), [course])
        self.assertContains(response, "Sky Course")

    def test_unpublished_courses_are_never_shown_in_search(self):
        published = make_course(
            self.author, title="Needle Published", description="Public needle."
        )
        unpublished = make_course(
            self.author,
            title="Needle Hidden",
            description="Secret needle.",
            is_published=False,
        )
        admin = User.objects.create_superuser(
            username="root",
            email="root@example.com",
            password="another-strong-password-123",
        )
        urls = {"q": "needle", "type": "courses"}

        anonymous = self.client.get(self.url, urls)
        self.client.force_login(self.author)
        author_view = self.client.get(self.url, urls)
        self.client.force_login(admin)
        admin_view = self.client.get(self.url, urls)

        for response in (anonymous, author_view, admin_view):
            self.assertContains(response, published.title)
            self.assertNotContains(response, unpublished.title)
            self.assertEqual(
                list(response.context["courses"]), [published]
            )

    def test_results_are_ordered_newest_first(self):
        older = make_course(self.author, title="needle older course")
        newer = make_course(self.author, title="needle newer course")
        base = timezone.now()
        Course.objects.filter(pk=older.pk).update(
            created_at=base - timedelta(hours=1)
        )
        Course.objects.filter(pk=newer.pk).update(created_at=base)

        response = self.client.get(
            self.url, {"q": "needle", "type": "courses"}
        )

        self.assertEqual(
            list(response.context["courses"]), [newer, older]
        )

    def test_course_results_are_paginated_twenty_per_page(self):
        for index in range(25):
            make_course(self.author, title=f"Needle Course {index}")

        first_page = self.client.get(
            self.url, {"q": "needle", "type": "courses"}
        )
        second_page = self.client.get(
            self.url, {"q": "needle", "type": "courses", "page": 2}
        )

        self.assertEqual(len(first_page.context["courses"]), 20)
        self.assertEqual(len(second_page.context["courses"]), 5)
        self.assertEqual(second_page.context["page_obj"].number, 2)


class UserSearchTests(TestCase):
    def setUp(self):
        self.url = reverse("search:home")
        self.searcher = make_user("ada")

    def test_matches_username_case_insensitively(self):
        alice = make_user("Alice")

        response = self.client.get(
            self.url, {"q": "alice", "type": "users"}
        )

        self.assertEqual(list(response.context["users"]), [alice])
        self.assertContains(response, "Alice")
        self.assertContains(
            response, reverse("accounts:profile_public", args=["Alice"])
        )

    def test_matches_profile_bio(self):
        bob = make_user("bob", bio="Loves quantum physics and art.")

        response = self.client.get(
            self.url, {"q": "quantum", "type": "users"}
        )

        self.assertEqual(list(response.context["users"]), [bob])
        self.assertContains(response, "bob")

    def test_results_are_ordered_by_username_ascending(self):
        zoe = make_user("needle_zoe")
        amy = make_user("needle_amy")
        mike = make_user("needle_mike")

        response = self.client.get(
            self.url, {"q": "needle", "type": "users"}
        )

        self.assertEqual(
            list(response.context["users"]), [amy, mike, zoe]
        )

    def test_users_without_a_match_are_excluded(self):
        match = make_user("needle_fan")
        non_match = make_user("someone_else", bio="Unrelated biography.")

        response = self.client.get(
            self.url, {"q": "needle", "type": "users"}
        )

        self.assertEqual(list(response.context["users"]), [match])
        self.assertNotContains(response, "someone_else")

    def test_user_rows_show_avatar_link_and_follower_count(self):
        person = make_user("needle_person")
        Follow.objects.create(follower=self.searcher, following=person)
        Follow.objects.create(follower=make_user("linus"), following=person)

        response = self.client.get(
            self.url, {"q": "needle", "type": "users"}
        )

        self.assertContains(response, "2 followers")
        self.assertContains(response, 'class="avatar avatar-small"')
        self.assertContains(
            response, reverse("accounts:profile_public", args=["needle_person"])
        )
        self.assertEqual(response.context["users"][0].follower_count, 2)

    def test_user_results_are_paginated_twenty_per_page(self):
        for index in range(25):
            make_user(f"needle_user_{index:02d}")

        first_page = self.client.get(
            self.url, {"q": "needle", "type": "users"}
        )
        second_page = self.client.get(
            self.url, {"q": "needle", "type": "users", "page": 2}
        )

        self.assertEqual(len(first_page.context["users"]), 20)
        self.assertEqual(len(second_page.context["users"]), 5)
        self.assertEqual(second_page.context["page_obj"].number, 2)


class AllResultsViewTests(TestCase):
    def setUp(self):
        self.author = make_user("ada")
        self.url = reverse("search:home")

    def test_all_view_shows_top_five_per_category_with_counts(self):
        for index in range(7):
            make_post(self.author, body=f"needle post {index}")
            make_course(self.author, title=f"Needle Course {index}")
            make_user(f"needle_user_{index}")

        response = self.client.get(self.url, {"q": "needle"})

        self.assertEqual(len(response.context["posts"]), 5)
        self.assertEqual(len(response.context["courses"]), 5)
        self.assertEqual(len(response.context["users"]), 5)
        self.assertEqual(response.context["post_count"], 7)
        self.assertEqual(response.context["course_count"], 7)
        self.assertEqual(response.context["user_count"], 7)
        self.assertEqual(response.context["total_results"], 21)
        self.assertEqual(
            response.content.decode().count("See all 7 results"), 3
        )

    def test_see_all_links_only_appear_for_categories_over_five(self):
        for index in range(5):
            make_post(self.author, body=f"needle post {index}")
        for index in range(6):
            make_course(self.author, title=f"Needle Course {index}")
        make_user("needle_user")

        response = self.client.get(self.url, {"q": "needle"})

        self.assertNotContains(response, "See all 5 results")
        self.assertNotContains(response, "See all 1 results")
        self.assertContains(response, "See all 6 results")
        self.assertContains(
            response,
            'class="search-see-all" href="?q=needle&amp;type=courses">See all 6 results</a>',
        )

    def test_all_view_has_no_pagination_controls(self):
        for index in range(7):
            make_post(self.author, body=f"needle post {index}")

        response = self.client.get(self.url, {"q": "needle"})

        self.assertNotContains(response, 'class="pagination"')
        self.assertNotContains(response, "Previous")
        self.assertNotContains(response, "Next")

    def test_all_view_empty_state_for_unmatched_query(self):
        make_post(self.author, body="A post about something else.")

        response = self.client.get(self.url, {"q": "missing"})

        self.assertContains(
            response, "No results for 'missing'. Try a different search."
        )
        self.assertEqual(response.context["total_results"], 0)
        self.assertNotContains(response, "search-section-title")


class SearchTypeTabTests(TestCase):
    def setUp(self):
        self.author = make_user("needle_author")
        self.post = make_post(self.author, body="needle post body")
        self.course = make_course(
            self.author, title="Needle Course", description="needle course body"
        )
        self.url = reverse("search:home")

    def test_all_tab_is_active_by_default(self):
        response = self.client.get(self.url, {"q": "needle"})

        self.assertEqual(response.context["active_type"], "all")
        self.assertContains(
            response,
            'class="search-tab is-active" href="?q=needle&amp;type=all" aria-current="page">All</a>',
        )
        self.assertNotContains(
            response, 'class="search-tab is-active" href="?q=needle&amp;type=posts"'
        )

    def test_tab_links_preserve_the_query(self):
        response = self.client.get(self.url, {"q": "needle", "type": "posts"})

        for value in ("all", "posts", "courses", "users"):
            self.assertContains(
                response, f'href="?q=needle&amp;type={value}"'
            )

    def test_each_type_tab_returns_its_own_results_and_active_state(self):
        expected = {
            "posts": ("needle post body", ["Needle Course"]),
            "courses": ("Needle Course", ["needle post body"]),
            "users": (
                f'href="{reverse("accounts:profile_public", args=["needle_author"])}"',
                ["needle post body", "Needle Course"],
            ),
        }
        for search_type, (shown, hidden) in expected.items():
            with self.subTest(search_type=search_type):
                response = self.client.get(
                    self.url, {"q": "needle", "type": search_type}
                )
                self.assertEqual(response.context["active_type"], search_type)
                self.assertContains(
                    response,
                    f'class="search-tab is-active" href="?q=needle&amp;type={search_type}" aria-current="page"',
                )
                self.assertContains(response, shown)
                for hidden_text in hidden:
                    self.assertNotContains(response, hidden_text)
                self.assertTrue(response.context[search_type])
                for other_type in ("posts", "courses", "users"):
                    if other_type != search_type:
                        self.assertEqual(response.context[other_type], [])

    def test_type_specific_empty_states(self):
        for search_type in ("posts", "courses", "users"):
            with self.subTest(search_type=search_type):
                response = self.client.get(
                    self.url, {"q": "missing", "type": search_type}
                )
                self.assertContains(
                    response,
                    "No results for 'missing'. Try a different search.",
                )


class SearchPaginationTests(TestCase):
    def setUp(self):
        self.author = make_user("ada")
        self.url = reverse("search:home")
        for index in range(25):
            make_post(self.author, body=f"needle post {index:02d}")

    def test_pagination_links_preserve_query_and_type(self):
        response = self.client.get(
            self.url, {"q": "needle", "type": "posts"}
        )

        self.assertContains(response, "Previous")
        self.assertContains(response, "Next")
        self.assertContains(
            response, 'href="?q=needle&amp;type=posts&amp;page=2"'
        )
        self.assertContains(response, 'class="pagination-link is-current"')

    def test_second_page_shows_correct_page_links_and_results(self):
        response = self.client.get(
            self.url, {"q": "needle", "type": "posts", "page": 2}
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["page_obj"].number, 2)
        self.assertEqual(len(response.context["posts"]), 5)
        self.assertContains(
            response, 'href="?q=needle&amp;type=posts&amp;page=1"'
        )
        self.assertContains(response, "Page 2")

    def test_out_of_range_and_invalid_page_numbers_return_404(self):
        out_of_range = self.client.get(
            self.url, {"q": "needle", "type": "posts", "page": 99}
        )
        invalid = self.client.get(
            self.url, {"q": "needle", "type": "posts", "page": "abc"}
        )

        self.assertEqual(out_of_range.status_code, 404)
        self.assertEqual(invalid.status_code, 404)

    def test_single_page_has_no_pagination_controls(self):
        Post.objects.exclude(body="needle post 00").delete()

        response = self.client.get(
            self.url, {"q": "needle", "type": "posts"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'class="pagination"')


class SearchNavTests(TestCase):
    def setUp(self):
        self.user = make_user("ada")

    def test_search_link_appears_for_anonymous_and_logged_in_everywhere(self):
        pages = [
            reverse("core:home"),
            reverse("feed:list"),
            reverse("search:home"),
        ]
        for logged_in in (False, True):
            if logged_in:
                self.client.force_login(self.user)
            else:
                self.client.logout()
            for page in pages:
                with self.subTest(logged_in=logged_in, page=page):
                    response = self.client.get(page)
                    self.assertContains(
                        response, f'href="{reverse("search:home")}"'
                    )

    def test_search_link_is_active_only_on_search_page(self):
        search_response = self.client.get(reverse("search:home"))
        home_response = self.client.get(reverse("core:home"))

        self.assertContains(
            search_response,
            f'class="nav-link is-active" href="{reverse("search:home")}" aria-current="page">Search</a>',
        )
        self.assertContains(
            home_response,
            f'class="nav-link" href="{reverse("search:home")}">Search</a>',
        )


class SearchSecurityTests(TestCase):
    def setUp(self):
        self.author = make_user("ada")
        self.url = reverse("search:home")

    def test_special_characters_do_not_error(self):
        make_post(self.author, body="100% pure science and a_b testing.")

        for query in ("'", '"', "%", "_", "100%", "a_b", "O'Reilly"):
            with self.subTest(query=query):
                response = self.client.get(self.url, {"q": query})
                self.assertEqual(response.status_code, 200)

    def test_sql_injection_attempt_does_not_error_or_drop_table(self):
        post = make_post(self.author, body="A normal post.")
        before = Post.objects.count()
        injection = "'; DROP TABLE feed_post;--"

        response = self.client.get(self.url, {"q": injection})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(Post.objects.count(), before)
        self.assertTrue(Post.objects.filter(pk=post.pk).exists())
        self.assertEqual(response.context["posts"], [])

    def test_script_tag_query_is_escaped_in_the_response(self):
        payload = "<script>alert(1)</script>"

        response = self.client.get(self.url, {"q": payload})

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, payload)
        self.assertContains(response, "&lt;script&gt;alert(1)&lt;/script&gt;")
