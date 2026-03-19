from django.db import migrations
from django.db.models import Sum


def calculate_used_storage(apps, schema_editor):
    UserStorage = apps.get_model("storage", "UserStorage")
    File = apps.get_model("content", "File")

    user_storages = UserStorage.objects.select_related("user").all()

    for storage in user_storages:
        used = (
            File.objects.filter(
                owner=storage.user,
                upload_status="completed",
            ).aggregate(total=Sum("size"))["total"]
            or 0
        )
        storage.used_storage = used

    UserStorage.objects.bulk_update(user_storages, ["used_storage"])


def reverse_calculate_used_storage(apps, schema_editor):
    UserStorage = apps.get_model("storage", "UserStorage")
    UserStorage.objects.all().update(used_storage=0)


class Migration(migrations.Migration):
    dependencies = [
        ("storage", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(
            calculate_used_storage,
            reverse_code=reverse_calculate_used_storage,
        ),
    ]
