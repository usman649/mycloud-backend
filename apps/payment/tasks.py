from celery import shared_task
from django.utils import timezone

from apps.payment.api.v1.business_logic.subscription import process_plan_change
from apps.storage.models import Plan, Subscription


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
            Plan.BillingPeriod.MONTHLY,
            Plan.BillingPeriod.YEARLY,
        ],
    )

    for subscription in subscriptions:
        try:
            process_plan_change(
                user=subscription.user,
                plan=subscription.plan,
                card_token=subscription.card_token,
            )
        except Exception:
            subscription.status = Subscription.Status.PAST_DUE
            subscription.save(update_fields=["status", "updated_at"])
