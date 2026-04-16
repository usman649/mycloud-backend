from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.authentication.models import User
from apps.core.exceptions import PlanException, SubscriptionError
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
        raise SubscriptionError(
            message="Free plan not found.",
            message_key="free_plan_not_found",
        )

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

    Subscription.objects.create(
        user=user,
        plan=free_plan,
        status=Subscription.Status.ACTIVE,
        starts_at=timezone.now(),
        ends_at=calculate_subscription_end(free_plan),
    )

    return storage


@transaction.atomic
def apply_plan_change(*, user, plan: Plan):
    if not plan.is_active:
        raise PlanException(
            message="Plan is not active.",
            message_key="inactive_plan",
        )

    now = timezone.now()
    storage = UserStorage.objects.get(user=user)
    subscription = Subscription.objects.get(user=user)

    if storage.used_storage > plan.storage:
        deletable_storage = storage.used_storage - plan.storage
        raise SubscriptionError(
            message="You used more storage than new plan allows.",
            message_key="more_storage",
            errors={"deletable_storage": deletable_storage},
        )

    subscription.plan = plan
    subscription.status = Subscription.Status.ACTIVE
    subscription.auto_renew = plan.billing_period in {
        Plan.BillingPeriod.MONTHLY,
        Plan.BillingPeriod.YEARLY,
    }
    subscription.starts_at = now
    subscription.ends_at = calculate_subscription_end(plan=plan)
    subscription.save(
        update_fields=[
            "plan",
            "status",
            "auto_renew",
            "starts_at",
            "ends_at",
            "updated_at",
        ]
    )

    storage.current_plan = plan
    storage.storage_limit = plan.storage
    storage.save(update_fields=["current_plan", "storage_limit", "updated_at"])

    if user.is_blocked:
        user.is_blocked = False
        user.save(update_fields=["is_blocked", "updated_at"])

    return subscription, storage


def get_current_user_subscription_info(user):
    storage = (
        UserStorage.objects.filter(user=user).select_related("current_plan").first()
    )

    subscription = Subscription.objects.get(user=user)

    plan = storage.current_plan
    if not plan:
        return {
            "plan_id": None,
            "plan_name": None,
            "billing_period": None,
            "starts_at": subscription.starts_at,
            "ends_at": subscription.ends_at,
            "storage_limit": storage.storage_limit,
            "used_storage": storage.used_storage,
            "available_storage": storage.available_storage,
        }

    return {
        "plan_id": plan.id,
        "plan_name": plan.name,
        "billing_period": plan.billing_period,
        "starts_at": subscription.starts_at,
        "ends_at": subscription.ends_at,
        "storage_limit": storage.storage_limit,
        "used_storage": storage.used_storage,
        "available_storage": storage.available_storage,
    }


@transaction.atomic
def expire_last_subscriptions_and_block_users():
    now = timezone.now()

    expired_subscription_ids = []
    blocked_user_ids = []

    users = User.objects.all()

    for user in users:
        subscription = Subscription.objects.get(user=user)

        if (
            subscription.status != Subscription.Status.ACTIVE
            or subscription.ends_at is None
            or subscription.ends_at >= now
        ):
            continue

        expired_subscription_ids.append(subscription.id)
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
