from celery import shared_task
from django.utils import timezone

from apps.payment.api.v1.business_logic.subscription import renew_subscription
from apps.storage.models import Subscription


@shared_task
def process_due_subscription_payments_task():
    subscriptions = Subscription.objects.select_related(
        "plan",
        "card_token",
        "user",
    ).filter(
        status=Subscription.Status.ACTIVE,
        auto_renew=True,
        ends_at__isnull=False,
        ends_at__lte=timezone.now(),
        plan__billing_period__in=[
            "monthly",
            "yearly",
        ],
    )

    for subscription in subscriptions:
        try:
            renew_subscription(subscription=subscription)
        except Exception:
            continue
