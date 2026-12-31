import re
from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core import mail
from django.db import IntegrityError, transaction
from django.template.defaultfilters import date as date_filter
from django.test import TestCase, override_settings
from django.urls import reverse

from social.models import Follow

from .models import Profile

User = get_user_model()
PASSWORD = "a-strong-password-123"


class UserModelTests(TestCase):
    def test_create_user_creates_a_profile(self):
        user = User.objects.create_user(
            username="ada",
            email="ada@example.com",
            password="a-strong-password-123",
        )

        self.assertEqual(user.email, "ada@example.com")
        self.assertTrue(user.check_password("a-strong-password-123"))
        self.assertFalse(user.is_staff)

        profile = Profile.objects.get(user=user)
        self.assertEqual(user.profile, profile)
        self.assertEqual(profile.display_name, "")
        self.assertEqual(profile.bio, "")

    def test_superuser_creation_also_creates_a_profile(self):
        admin = User.objects.create_superuser(
            username="root",
            email="root@example.com",
            password="another-strong-password-123",
        )

        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.is_superuser)
        self.assertTrue(Profile.objects.filter(user=admin).exists())

    def test_email_must_be_unique(self):
        User.objects.create_user(
            username="first",
            email="shared@example.com",
            password="a-strong-password-123",
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                User.objects.create_user(
                    username="second",
                    email="shared@example.com",
                    password="a-strong-password-123",
                )

    def test_user_str_returns_username(self):
        user = User.objects.create_user(
            username="grace",
            email="grace@example.com",
            password="a-strong-password-123",
        )

        self.assertEqual(str(user), "grace")


class ProfileModelTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="linus",
            email="linus@example.com",
            password="a-strong-password-123",
        )

    def test_profile_str_uses_display_name_when_present(self):
        self.user.profile.display_name = "Linus"
        self.user.profile.save()

        self.assertEqual(str(self.user.profile), "Linus")

    def test_profile_str_falls_back_to_username(self):
        self.assertEqual(str(self.user.profile), "linus")

    def test_profile_is_deleted_with_its_user(self):
        user_pk = self.user.pk
        self.user.delete()

        self.assertFalse(Profile.objects.filter(user_id=user_pk).exists())


class SignUpTests(TestCase):
    def setUp(self):
        self.url = reverse("accounts:signup")
        self.data = {
            "email": "new@example.com",
            "username": "newuser",
            "password1": "Cyborg!Pass2026",
            "password2": "Cyborg!Pass2026",
        }

    def test_signup_page_renders_all_fields(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/signup.html")
        for field in ("email", "username", "password1", "password2"):
            self.assertContains(response, f'name="{field}"')

    def test_valid_signup_creates_user_profile_and_logs_in(self):
        response = self.client.post(self.url, self.data)

        self.assertRedirects(response, reverse("accounts:profile"))
        user = User.objects.get(email="new@example.com")
        self.assertEqual(user.username, "newuser")
        self.assertTrue(user.check_password(self.data["password1"]))
        self.assertTrue(Profile.objects.filter(user=user).exists())
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)

        profile_page = self.client.get(reverse("accounts:profile"))
        self.assertContains(profile_page, "newuser")

    def test_signup_normalizes_email_to_lowercase(self):
        self.data["email"] = "New.User@Example.COM"

        response = self.client.post(self.url, self.data)

        self.assertRedirects(response, reverse("accounts:profile"))
        self.assertTrue(User.objects.filter(email="new.user@example.com").exists())

    def test_signup_rejects_duplicate_email_case_insensitively(self):
        User.objects.create_user(
            username="existing", email="taken@example.com", password=PASSWORD
        )
        self.data["email"] = "TAKEN@example.com"

        response = self.client.post(self.url, self.data)

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "An account with this email already exists.",
            response.context["form"].errors["email"],
        )
        self.assertEqual(User.objects.filter(email__iexact="taken@example.com").count(), 1)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_signup_rejects_duplicate_username(self):
        User.objects.create_user(
            username="NewUser", email="existing@example.com", password=PASSWORD
        )

        response = self.client.post(self.url, self.data)

        self.assertEqual(response.status_code, 200)
        self.assertIn("username", response.context["form"].errors)
        self.assertFalse(User.objects.filter(email="new@example.com").exists())

    def test_signup_rejects_username_containing_at_sign(self):
        self.data["username"] = "user@example"

        response = self.client.post(self.url, self.data)

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "Username may not contain the '@' character.",
            response.context["form"].errors["username"],
        )
        self.assertFalse(User.objects.filter(email="new@example.com").exists())

    def test_signup_rejects_mismatched_passwords(self):
        self.data["password2"] = "Different!Pass2026"

        response = self.client.post(self.url, self.data)

        self.assertEqual(response.status_code, 200)
        self.assertIn("password2", response.context["form"].errors)
        self.assertFalse(User.objects.filter(email="new@example.com").exists())

    def test_signup_rejects_weak_password(self):
        self.data["password1"] = "12345"
        self.data["password2"] = "12345"

        response = self.client.post(self.url, self.data)

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors)
        self.assertFalse(User.objects.filter(email="new@example.com").exists())

    def test_logged_in_user_is_redirected_away_from_signup(self):
        user = User.objects.create_user(
            username="ada", email="ada@example.com", password=PASSWORD
        )
        self.client.force_login(user)

        response = self.client.get(self.url)

        self.assertRedirects(response, reverse("accounts:profile"))


class LoginTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="ada", email="ada@example.com", password=PASSWORD
        )
        self.url = reverse("accounts:login")

    def test_login_page_renders_with_email_or_username_label(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/login.html")
        self.assertContains(response, "Email or username")

    def test_login_with_username(self):
        response = self.client.post(
            self.url, {"username": "ada", "password": PASSWORD}
        )

        self.assertRedirects(response, reverse("accounts:profile"))
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.user.pk)

    def test_login_with_email(self):
        response = self.client.post(
            self.url, {"username": "ada@example.com", "password": PASSWORD}
        )

        self.assertRedirects(response, reverse("accounts:profile"))
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.user.pk)

    def test_login_with_email_is_case_insensitive(self):
        response = self.client.post(
            self.url, {"username": "ADA@Example.COM", "password": PASSWORD}
        )

        self.assertRedirects(response, reverse("accounts:profile"))
        self.assertIn("_auth_user_id", self.client.session)

    def test_login_with_wrong_password_fails(self):
        response = self.client.post(
            self.url, {"username": "ada@example.com", "password": "wrong-password"}
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertContains(
            response, "Please enter a correct email or username and password."
        )

    def test_login_with_unknown_identity_fails(self):
        response = self.client.post(
            self.url, {"username": "nobody@example.com", "password": PASSWORD}
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertTrue(response.context["form"].non_field_errors())

    def test_inactive_user_cannot_login(self):
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])

        response = self.client.post(
            self.url, {"username": "ada", "password": PASSWORD}
        )

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertTrue(response.context["form"].non_field_errors())

    def test_login_respects_next_parameter(self):
        next_url = reverse("feed:placeholder")

        response = self.client.post(
            f"{self.url}?next={next_url}",
            {"username": "ada", "password": PASSWORD},
        )

        self.assertRedirects(response, next_url)

    def test_logged_in_user_is_redirected_away_from_login(self):
        self.client.force_login(self.user)

        response = self.client.get(self.url)

        self.assertRedirects(response, reverse("accounts:profile"))


class LogoutTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="ada", email="ada@example.com", password=PASSWORD
        )
        self.url = reverse("accounts:logout")

    def test_logout_via_post_ends_session_and_redirects_home(self):
        self.client.force_login(self.user)

        response = self.client.post(self.url)

        self.assertRedirects(response, "/")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout_rejects_get_requests(self):
        self.client.force_login(self.user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 405)
        self.assertIn("_auth_user_id", self.client.session)


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    DEFAULT_FROM_EMAIL="Cyborgist <noreply@cyborgist.local>",
)
class PasswordResetTests(TestCase):
    def setUp(self):
        mail.outbox.clear()
        self.user = User.objects.create_user(
            username="ada", email="ada@example.com", password=PASSWORD
        )
        self.reset_url = reverse("accounts:password_reset")

    def request_reset(self, email="ada@example.com"):
        return self.client.post(self.reset_url, {"email": email})

    def reset_link_from_email(self):
        self.assertEqual(len(mail.outbox), 1)
        match = re.search(r"https?://\S+", mail.outbox[0].body)
        self.assertIsNotNone(match)
        return match.group(0)

    def confirm_url_from_email(self):
        self.request_reset()
        link = self.reset_link_from_email()
        response = self.client.get(link)
        self.assertEqual(response.status_code, 302)
        return response.url

    def test_login_page_links_to_password_reset(self):
        response = self.client.get(reverse("accounts:login"))

        self.assertContains(response, f'href="{self.reset_url}"')
        self.assertContains(response, "Forgot your password?")
        self.assertNotContains(response, "Password reset by email is not available yet.")

    def test_password_reset_form_page_renders(self):
        response = self.client.get(self.reset_url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/password_reset_form.html")
        self.assertContains(response, "Reset your password")
        self.assertContains(
            response,
            "Enter your email address and we'll send you a link to reset your password.",
        )
        self.assertContains(response, 'name="email"')
        self.assertContains(response, "Send reset link")
        self.assertContains(response, f'href="{reverse("accounts:login")}"')

    def test_valid_email_sends_password_reset_message(self):
        response = self.request_reset()

        self.assertRedirects(response, reverse("accounts:password_reset_done"))
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.to, ["ada@example.com"])
        self.assertEqual(message.from_email, settings.DEFAULT_FROM_EMAIL)
        self.assertEqual(message.subject, "Reset your Cyborgist password")
        self.assertNotIn("\n", message.subject)
        self.assertIn("Hello ada,", message.body)
        self.assertIn("reset the password for your Cyborgist account", message.body)
        self.assertIn("If you did not request a password reset", message.body)

        link = self.reset_link_from_email()
        self.assertTrue(link.startswith("http://testserver/accounts/password-reset/"))

    def test_unknown_email_redirects_without_sending_email(self):
        response = self.request_reset("nobody@example.com")

        self.assertRedirects(response, reverse("accounts:password_reset_done"))
        self.assertEqual(mail.outbox, [])

    def test_inactive_user_gets_no_reset_email(self):
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])

        response = self.request_reset()

        self.assertRedirects(response, reverse("accounts:password_reset_done"))
        self.assertEqual(mail.outbox, [])

    def test_invalid_email_shows_validation_error(self):
        response = self.request_reset("not-an-email")

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/password_reset_form.html")
        self.assertIn("email", response.context["form"].errors)
        self.assertEqual(mail.outbox, [])

    def test_email_lookup_is_case_insensitive(self):
        response = self.request_reset("ADA@Example.COM")

        self.assertRedirects(response, reverse("accounts:password_reset_done"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["ada@example.com"])

    def test_done_page_explains_next_step_without_revealing_accounts(self):
        response = self.client.get(reverse("accounts:password_reset_done"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/password_reset_done.html")
        self.assertContains(response, "Check your email")
        self.assertContains(
            response,
            "If an account exists for that email address, we've sent password reset instructions.",
        )
        self.assertContains(response, "or the terminal in local development")
        self.assertContains(response, f'href="{reverse("accounts:login")}"')

    def test_complete_page_confirms_reset_and_links_to_login(self):
        response = self.client.get(reverse("accounts:password_reset_complete"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/password_reset_complete.html")
        self.assertContains(response, "Password reset complete")
        self.assertContains(
            response,
            "Your password has been set. You can now log in with your new password.",
        )
        self.assertContains(response, f'href="{reverse("accounts:login")}"')
        self.assertContains(response, "Go to login")

    def test_reset_link_redirects_to_token_free_url_and_shows_form(self):
        self.request_reset()
        link = self.reset_link_from_email()

        redirect = self.client.get(link)

        self.assertEqual(redirect.status_code, 302)
        token = urlsplit(link).path.rstrip("/").split("/")[-1]
        self.assertNotIn(token, redirect.url)
        self.assertTrue(redirect.url.endswith("/set-password/"))

        response = self.client.get(redirect.url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/password_reset_confirm.html")
        self.assertTrue(response.context["validlink"])
        self.assertContains(response, 'name="new_password1"')
        self.assertContains(response, 'name="new_password2"')
        self.assertContains(response, "Set new password")

    def test_getting_reset_form_does_not_change_password(self):
        confirm_url = self.confirm_url_from_email()

        self.client.get(confirm_url)

        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(PASSWORD))

    def test_valid_reset_changes_password_and_redirects_to_complete(self):
        confirm_url = self.confirm_url_from_email()
        new_password = "NewStrong!Pass2026"

        response = self.client.post(
            confirm_url,
            {"new_password1": new_password, "new_password2": new_password},
        )

        self.assertRedirects(response, reverse("accounts:password_reset_complete"))
        self.user.refresh_from_db()
        self.assertFalse(self.user.check_password(PASSWORD))
        self.assertTrue(self.user.check_password(new_password))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_old_password_fails_and_new_password_logs_in_after_reset(self):
        confirm_url = self.confirm_url_from_email()
        new_password = "NewStrong!Pass2026"
        self.client.post(
            confirm_url,
            {"new_password1": new_password, "new_password2": new_password},
        )

        old_login = self.client.post(
            reverse("accounts:login"),
            {"username": "ada@example.com", "password": PASSWORD},
        )
        self.assertEqual(old_login.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

        new_login = self.client.post(
            reverse("accounts:login"),
            {"username": "ada@example.com", "password": new_password},
        )
        self.assertRedirects(new_login, reverse("accounts:profile"))
        self.assertEqual(int(self.client.session["_auth_user_id"]), self.user.pk)

    def test_mismatched_new_passwords_are_rejected(self):
        confirm_url = self.confirm_url_from_email()

        response = self.client.post(
            confirm_url,
            {
                "new_password1": "NewStrong!Pass2026",
                "new_password2": "Different!Pass2026",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("new_password2", response.context["form"].errors)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(PASSWORD))

    def test_weak_new_password_is_rejected(self):
        confirm_url = self.confirm_url_from_email()

        response = self.client.post(
            confirm_url,
            {"new_password1": "12345", "new_password2": "12345"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(PASSWORD))

    def test_invalid_token_shows_expired_link_message(self):
        url = reverse(
            "accounts:password_reset_confirm",
            kwargs={"uidb64": "Mg", "token": "invalid-token"},
        )

        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/password_reset_confirm.html")
        self.assertFalse(response.context["validlink"])
        self.assertContains(
            response, "This password reset link is invalid or has expired."
        )
        self.assertContains(response, "Please request a new one.")
        self.assertContains(response, f'href="{self.reset_url}"')
        self.assertNotContains(response, 'name="new_password1"')

    def test_invalid_uid_shows_expired_link_message(self):
        url = reverse(
            "accounts:password_reset_confirm",
            kwargs={"uidb64": "not-a-valid-uid", "token": "invalid-token"},
        )

        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context["validlink"])
        self.assertContains(
            response, "This password reset link is invalid or has expired."
        )
        self.assertContains(response, f'href="{self.reset_url}"')

    def test_reset_token_cannot_be_reused_after_password_change(self):
        self.request_reset()
        link = self.reset_link_from_email()
        confirm_url = self.client.get(link).url
        new_password = "NewStrong!Pass2026"
        self.client.post(
            confirm_url,
            {"new_password1": new_password, "new_password2": new_password},
        )

        response = self.client.get(link)

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context["validlink"])
        self.assertContains(
            response, "This password reset link is invalid or has expired."
        )
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(new_password))

    def test_reset_pages_extend_base_with_one_main_landmark(self):
        response = self.client.get(self.reset_url)

        self.assertContains(response, '<main id="main-content">', count=1)
        self.assertContains(response, "<h1", count=1)
        self.assertContains(response, 'class="skip-link"', count=1)

    def test_no_email_is_sent_on_get(self):
        response = self.client.get(self.reset_url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(mail.outbox, [])


class ProfileViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="ada", email="ada@example.com", password=PASSWORD
        )
        self.user.profile.bio = "I study mathematics and art."
        self.user.profile.save()

    def test_profile_requires_login(self):
        url = reverse("accounts:profile")

        response = self.client.get(url)

        self.assertRedirects(response, f"{reverse('accounts:login')}?next={url}")

    def test_profile_edit_requires_login(self):
        url = reverse("accounts:profile_edit")

        response = self.client.get(url)

        self.assertRedirects(response, f"{reverse('accounts:login')}?next={url}")

    def test_profile_shows_own_details_and_edit_hint(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("accounts:profile"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/profile.html")
        self.assertContains(response, "ada")
        self.assertContains(response, "ada@example.com")
        self.assertContains(response, "I study mathematics and art.")
        self.assertContains(response, date_filter(self.user.date_joined, "F j, Y"))
        self.assertContains(
            response,
            "Use Edit profile to update your public username and bio. "
            "Your email stays private.",
        )

    def test_profile_shows_empty_bio_placeholder(self):
        self.user.profile.bio = ""
        self.user.profile.save()
        self.client.force_login(self.user)

        response = self.client.get(reverse("accounts:profile"))

        self.assertContains(response, "No bio yet.")


class PublicProfileTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="grace", email="grace@example.com", password=PASSWORD
        )
        self.user.profile.bio = "I write about science and philosophy."
        self.user.profile.save()
        self.url = reverse("accounts:profile_public", args=["grace"])

    def test_public_profile_shows_public_fields_and_hides_email(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/profile_public.html")
        self.assertContains(response, "grace")
        self.assertContains(response, "I write about science and philosophy.")
        self.assertContains(response, date_filter(self.user.date_joined, "F j, Y"))
        self.assertNotContains(response, "grace@example.com")

    def test_public_profile_still_hides_email_from_other_logged_in_users(self):
        viewer = User.objects.create_user(
            username="viewer", email="viewer@example.com", password=PASSWORD
        )
        self.client.force_login(viewer)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "grace@example.com")

    def test_public_profile_shows_placeholder_when_bio_is_empty(self):
        self.user.profile.bio = ""
        self.user.profile.save()

        response = self.client.get(self.url)

        self.assertContains(response, "No bio yet.")

    def test_unknown_username_returns_404(self):
        response = self.client.get(
            reverse("accounts:profile_public", args=["does-not-exist"])
        )

        self.assertEqual(response.status_code, 404)


class ProfileEditTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="ada", email="ada@example.com", password=PASSWORD
        )
        self.url = reverse("accounts:profile_edit")

    def test_edit_page_renders_current_values(self):
        self.user.profile.bio = "Old bio."
        self.user.profile.save()
        self.client.force_login(self.user)

        response = self.client.get(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "accounts/profile_edit.html")
        self.assertContains(response, "Old bio.")
        self.assertEqual(response.context["form"].initial["username"], "ada")

    def test_edit_updates_bio_and_username_and_persists(self):
        self.client.force_login(self.user)

        response = self.client.post(
            self.url, {"username": "ada.lovelace", "bio": "First programmer."}, follow=True
        )

        self.assertRedirects(response, reverse("accounts:profile"))
        self.user.refresh_from_db()
        self.user.profile.refresh_from_db()
        self.assertEqual(self.user.username, "ada.lovelace")
        self.assertEqual(self.user.profile.bio, "First programmer.")
        self.assertContains(response, "ada.lovelace")
        self.assertContains(response, "First programmer.")
        self.assertContains(response, "Your profile has been updated.")

    def test_edit_allows_clearing_bio(self):
        self.user.profile.bio = "Old bio."
        self.user.profile.save()
        self.client.force_login(self.user)

        response = self.client.post(self.url, {"username": "ada", "bio": ""})

        self.assertRedirects(response, reverse("accounts:profile"))
        self.user.profile.refresh_from_db()
        self.assertEqual(self.user.profile.bio, "")

    def test_edit_rejects_username_taken_by_another_user(self):
        User.objects.create_user(
            username="grace", email="grace@example.com", password=PASSWORD
        )
        self.client.force_login(self.user)

        response = self.client.post(self.url, {"username": "Grace", "bio": "Updated."})

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "This username is already taken.",
            response.context["form"].errors["username"],
        )
        self.user.refresh_from_db()
        self.user.profile.refresh_from_db()
        self.assertEqual(self.user.username, "ada")
        self.assertEqual(self.user.profile.bio, "")

    def test_edit_rejects_at_sign_in_username(self):
        self.client.force_login(self.user)

        response = self.client.post(self.url, {"username": "ada@example", "bio": ""})

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "Username may not contain the '@' character.",
            response.context["form"].errors["username"],
        )

    def test_edit_rejects_bio_longer_than_limit(self):
        self.client.force_login(self.user)

        response = self.client.post(self.url, {"username": "ada", "bio": "x" * 501})

        self.assertEqual(response.status_code, 200)
        self.assertIn("bio", response.context["form"].errors)
        self.user.profile.refresh_from_db()
        self.assertEqual(self.user.profile.bio, "")

    def test_edit_does_not_change_email(self):
        self.client.force_login(self.user)

        response = self.client.post(
            self.url,
            {"username": "ada", "bio": "New bio.", "email": "hacked@example.com"},
        )

        self.assertRedirects(response, reverse("accounts:profile"))
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "ada@example.com")


class NavigationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="ada", email="ada@example.com", password=PASSWORD
        )
        self.existing_links = (
            "core:home",
            "core:about",
            "feed:placeholder",
            "courses:placeholder",
            "core:carender",
            "core:caromputer",
        )

    def test_anonymous_home_nav_shows_signup_and_login(self):
        response = self.client.get(reverse("core:home"))

        self.assertContains(response, f'href="{reverse("accounts:signup")}"')
        self.assertContains(response, f'href="{reverse("accounts:login")}"')
        self.assertNotContains(response, f'href="{reverse("accounts:profile")}"')
        self.assertNotContains(response, f'action="{reverse("accounts:logout")}"')
        for name in self.existing_links:
            self.assertContains(response, reverse(name))

    def test_authenticated_home_nav_shows_profile_and_logout(self):
        self.client.force_login(self.user)

        response = self.client.get(reverse("core:home"))

        self.assertContains(response, f'href="{reverse("accounts:profile")}"')
        self.assertContains(response, f'action="{reverse("accounts:logout")}"')
        self.assertContains(response, "Logout")
        self.assertNotContains(response, f'href="{reverse("accounts:signup")}"')
        self.assertNotContains(response, f'href="{reverse("accounts:login")}"')
        for name in self.existing_links:
            self.assertContains(response, reverse(name))


class SocialProfileIntegrationTests(TestCase):
    def setUp(self):
        self.grace = User.objects.create_user(
            username="grace", email="grace@example.com", password=PASSWORD
        )
        self.ada = User.objects.create_user(
            username="ada", email="ada@example.com", password=PASSWORD
        )
        self.linus = User.objects.create_user(
            username="linus", email="linus@example.com", password=PASSWORD
        )
        self.profile_url = reverse("accounts:profile_public", args=["grace"])
        self.toggle_url = reverse("social:follow_toggle", args=["grace"])

    def test_public_profile_shows_counts_linking_to_both_lists(self):
        Follow.objects.create(follower=self.ada, following=self.grace)
        Follow.objects.create(follower=self.linus, following=self.grace)
        Follow.objects.create(follower=self.grace, following=self.ada)

        response = self.client.get(self.profile_url)

        self.assertContains(response, "2 followers")
        self.assertContains(response, "1 following")
        self.assertContains(
            response,
            f'href="{reverse("social:followers_list", args=["grace"])}"',
        )
        self.assertContains(
            response,
            f'href="{reverse("social:following_list", args=["grace"])}"',
        )
        self.assertContains(response, "&middot;")

    def test_public_profile_hides_follow_form_for_anonymous(self):
        response = self.client.get(self.profile_url)

        self.assertContains(response, "0 followers")
        self.assertContains(response, "0 following")
        self.assertNotContains(response, self.toggle_url)
        self.assertNotContains(response, "profile-follow-form")

    def test_public_profile_hides_follow_form_on_own_profile(self):
        self.client.force_login(self.grace)

        response = self.client.get(self.profile_url)

        self.assertNotContains(response, self.toggle_url)
        self.assertNotContains(response, "profile-follow-form")
        self.assertContains(response, "0 followers")

    def test_logged_in_viewer_sees_follow_then_unfollow_button(self):
        self.client.force_login(self.ada)

        initial = self.client.get(self.profile_url)

        self.assertContains(
            initial, f'action="{self.toggle_url}"'
        )
        self.assertContains(initial, "profile-follow-form")
        self.assertContains(initial, 'aria-label="Follow grace"')
        self.assertContains(initial, ">Follow</button>")

        self.client.post(self.toggle_url, {"next": self.profile_url})
        after_follow = self.client.get(self.profile_url)

        self.assertContains(after_follow, 'aria-label="Unfollow grace"')
        self.assertContains(after_follow, ">Unfollow</button>")
        self.assertContains(after_follow, "button-secondary")

    def test_counts_on_public_profile_update_after_follow_and_unfollow(self):
        self.client.force_login(self.ada)

        before = self.client.get(self.profile_url)
        self.assertContains(before, "0 followers")
        self.assertContains(before, "0 following")

        followed = self.client.post(
            self.toggle_url, {"next": self.profile_url}, follow=True
        )
        self.assertRedirects(followed, self.profile_url)
        self.assertContains(followed, "Followed grace.")
        self.assertContains(followed, "1 follower")
        self.assertContains(followed, "0 following")

        unfollowed = self.client.post(
            self.toggle_url, {"next": self.profile_url}, follow=True
        )
        self.assertRedirects(unfollowed, self.profile_url)
        self.assertContains(unfollowed, "Unfollowed grace.")
        self.assertContains(unfollowed, "0 followers")
        self.assertContains(unfollowed, "0 following")

    def test_own_profile_shows_counts_and_links_without_follow_button(self):
        Follow.objects.create(follower=self.ada, following=self.linus)
        Follow.objects.create(follower=self.grace, following=self.ada)
        self.client.force_login(self.ada)

        response = self.client.get(reverse("accounts:profile"))

        self.assertContains(response, "1 follower")
        self.assertContains(response, "1 following")
        self.assertContains(
            response,
            f'href="{reverse("social:followers_list", args=["ada"])}"',
        )
        self.assertContains(
            response,
            f'href="{reverse("social:following_list", args=["ada"])}"',
        )
        self.assertNotContains(response, "profile-follow-form")
        self.assertNotContains(
            response, reverse("social:follow_toggle", args=["ada"])
        )
