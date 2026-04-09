from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.authentication.models import User
from apps.core.exceptions import SubscriptionError
from apps.storage.models import Plan, Subscription, UserStorage


def calculate_subscription_end(plan: Plan):
    now = timezone.now()

    if plan.billing_period == Plan.BillingPeriod.MONTHLY:
        return now + timedelta(days=30)

    if plan.billing_period == Plan.BillingPeriod.YEARLY:
        return now + timedelta(days=365)

    return None


def get_free_plan() -> Plan:
    free_plan = (
        Plan.objects.filter(
            billing_period=Plan.BillingPeriod.FREE,
            is_active=True,
        )
        .order_by("id")
        .first()
    )

    if not free_plan:
        raise SubscriptionError("Free plan not found. Create free plan first.")

    return free_plan


@transaction.atomic
def create_default_free_subscription_for_user(user):
    free_plan = get_free_plan()

    storage, _ = UserStorage.objects.get_or_create(
        user=user,
        defaults={
            "current_plan": free_plan,
            "storage_limit": free_plan.storage,
            "used_storage": 0,
        },
    )

    has_active_subscription = Subscription.objects.filter(
        user=user,
        status=Subscription.Status.ACTIVE,
    ).exists()

    if not has_active_subscription:
        Subscription.objects.create(
            user=user,
            plan=free_plan,
            status=Subscription.Status.ACTIVE,
            starts_at=timezone.now(),
            ends_at=calculate_subscription_end(free_plan),
        )

    changed_fields = []

    if storage.current_plan_id != free_plan.id:
        storage.current_plan = free_plan
        changed_fields.append("current_plan")

    if storage.storage_limit != free_plan.storage:
        storage.storage_limit = free_plan.storage
        changed_fields.append("storage_limit")

    if changed_fields:
        storage.save(update_fields=changed_fields + ["updated_at"])

    return storage


@transaction.atomic
def upgrade_user_plan(user, plan: Plan):
    if not plan.is_active:
        raise SubscriptionError()

    storage, _ = UserStorage.objects.get_or_create(
        user=user,
        defaults={
            "current_plan": plan,
            "storage_limit": plan.storage,
            "used_storage": 0,
        },
    )

    Subscription.objects.filter(
        user=user,
        status=Subscription.Status.ACTIVE,
    ).update(status=Subscription.Status.EXPIRED)

    subscription = Subscription.objects.create(
        user=user,
        plan=plan,
        status=Subscription.Status.ACTIVE,
        starts_at=timezone.now(),
        ends_at=calculate_subscription_end(plan),
    )

    storage.current_plan = plan
    storage.storage_limit = plan.storage
    storage.save(update_fields=["current_plan", "storage_limit", "updated_at"])

    if user.is_blocked:
        user.is_blocked = False
        user.save(update_fields=["is_blocked"])

    return subscription, storage


def get_current_user_subscription_info(user):
    storage = (
        UserStorage.objects.filter(user=user).select_related("current_plan").first()
    )

    if not storage:
        storage = create_default_free_subscription_for_user(user)

    plan = storage.current_plan

    return {
        "plan_id": plan.id if plan else None,
        "plan_name": plan.name if plan else None,
        "billing_period": plan.billing_period if plan else None,
        "storage_limit": storage.storage_limit,
        "used_storage": storage.used_storage,
        "available_storage": storage.available_storage,
    }


@transaction.atomic
def expire_last_subscriptions_and_block_users():
    now = timezone.now()

    expired_subscription_ids = []
    blocked_user_ids = []

    users = User.objects.prefetch_related("subscriptions").all()

    for user in users:
        last_subscription = (
            user.subscriptions.select_related("plan")
            .order_by("-starts_at", "-id")
            .first()
        )

        if not last_subscription:
            continue

        if last_subscription.status != Subscription.Status.ACTIVE:
            continue

        if last_subscription.ends_at is None:
            continue

        if last_subscription.ends_at >= now:
            continue

        expired_subscription_ids.append(last_subscription.id)
        blocked_user_ids.append(user.id)

    if expired_subscription_ids:
        Subscription.objects.filter(id__in=expired_subscription_ids).update(
            status=Subscription.Status.EXPIRED
        )

    if blocked_user_ids:
        User.objects.filter(id__in=blocked_user_ids).update(is_blocked=True)

    return {
        "expired_subscriptions_count": len(expired_subscription_ids),
        "blocked_users_count": len(blocked_user_ids),
    }
