from django.db import migrations


def mark_existing_instructors(apps, schema_editor):
    """Backfill the instructor role for existing superusers and course authors.

    The reverse operation is a no-op: undoing the schema migration removes the
    field entirely, and re-running this forward migration on the same data is
    idempotent.
    """
    User = apps.get_model("accounts", "User")
    User.objects.filter(is_superuser=True).update(is_instructor=True)
    User.objects.filter(courses_created__isnull=False).distinct().update(
        is_instructor=True
    )


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0002_user_is_instructor"),
        ("courses", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(
            mark_existing_instructors,
            migrations.RunPython.noop,
        ),
    ]
