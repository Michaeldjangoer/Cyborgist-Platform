from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase

from .models import Profile

User = get_user_model()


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
