from datetime import timedelta
from django.db import migrations
from django.utils import timezone

def calculate_subscription_end(plan):
    now = timezone.now()
    if plan.billing_period == 'monthly':
        return now + timedelta(days=30)
    if plan.billing_period == 'yearly':
        return now + timedelta(days=365)
    return None

def backfill_free_subscriptions(apps, schema_editor):
    User = apps.get_model('authentication', 'User')
    Subscription = apps.get_model('storage', 'Subscription')
    Plan = apps.get_model('storage', 'Plan')
    UserStorage = apps.get_model('storage', 'UserStorage')

    free_plan = Plan.objects.filter(
        billing_period='free',
        is_active=True,
    ).order_by("id").first()

    if not free_plan:
        return

    subscribed_user_ids = Subscription.objects.values_list('user_id', flat=True)
    users_without_sub = User.objects.exclude(id__in=subscribed_user_ids)

    for user in users_without_sub:
        UserStorage.objects.get_or_create(
            user=user,
            defaults={
                "current_plan": free_plan,
                "storage_limit": getattr(free_plan, 'storage', 0),
                "used_storage": 0,
            },
        )

        Subscription.objects.create(
            user=user,
            plan=free_plan,
            status='active',
            starts_at=timezone.now(),
            ends_at=calculate_subscription_end(free_plan),
        )

class Migration(migrations.Migration):
    dependencies = [
        ('storage', '0004_plan_userstorage_current_plan_planitem_subscription'),
        ('authentication', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(backfill_free_subscriptions),
    ]
