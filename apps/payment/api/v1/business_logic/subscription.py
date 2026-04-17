from django.db import transaction
from django.utils import timezone

from apps.core.exceptions import (
    PaymentException,
    PlanException,
    SubscriptionError,
)
from apps.payment.client import ClickClient
from apps.payment.models import PaymentTransaction, UserCardToken
from apps.storage.api.v1.business_logic.subscription import apply_plan_change
from apps.storage.models import Plan, UserStorage


def should_auto_renew(*, plan):
    return plan.billing_period in {
        Plan.BillingPeriod.MONTHLY,
        Plan.BillingPeriod.YEARLY,
    }


def generate_transaction_parameter(*, user_id, plan_id):
    return f"user_{user_id}_plan_{plan_id}_{int(timezone.now().timestamp())}"


def get_user_card_for_payment(*, user, card_token_id=None):
    if card_token_id:
        card_token = UserCardToken.objects.filter(
            user=user, status=UserCardToken.Status.VERIFIED, id=card_token_id
        ).first()

        if card_token:
            return card_token

        raise PaymentException(
            message="Card not found.",
            message_key="card_not_found",
        )

    card_token = UserCardToken.objects.filter(
        user=user, status=UserCardToken.Status.VERIFIED, is_default=True
    ).first()

    if card_token:
        return card_token

    raise PaymentException(
        message="Verified default card not found.",
        message_key="verified_default_card_not_found",
    )


def validate_plan_change(*, user, plan: Plan) -> UserStorage:
    if not plan.is_active:
        raise PlanException(
            message="Plan is not active.",
            message_key="inactive_plan",
        )

    storage = UserStorage.objects.select_related("user").get(user=user)

    if storage.used_storage > plan.storage:
        deletable_storage = storage.used_storage - plan.storage
        raise SubscriptionError(
            message="You used more storage than the new plan allows.",
            message_key="more_storage",
            errors={"deletable_storage": deletable_storage},
        )

    return storage


@transaction.atomic
def process_plan_change(*, user, plan, card_token=None):
    validate_plan_change(user=user, plan=plan)

    if plan.billing_period == Plan.BillingPeriod.FREE:
        subscription, storage = apply_plan_change(user=user, plan=plan)
        subscription.card_token = None
        subscription.save(update_fields=["card_token", "updated_at"])
        return subscription, storage

    if card_token is None:
        card_token = get_user_card_for_payment(user=user)

    if card_token.status != UserCardToken.Status.VERIFIED:
        raise PaymentException(
            message="Card is not verified.",
            message_key="card_not_verified",
        )

    payment_transaction = PaymentTransaction.objects.create(
        user=user,
        plan=plan,
        card_token=card_token,
        amount=plan.price,
        type=(
            PaymentTransaction.Type.ONE_TIME
            if plan.billing_period == Plan.BillingPeriod.LIFETIME
            else PaymentTransaction.Type.INITIAL
        ),
        status=PaymentTransaction.Status.PENDING,
        merchant_trans_id=generate_transaction_parameter(
            user_id=user.id,
            plan_id=plan.id,
        ),
    )

    client = ClickClient()

    try:
        response = client.pay_with_token(
            card_token=card_token.token,
            amount=plan.price,
            transaction_parameter=payment_transaction.merchant_trans_id,
        )
    except Exception as exc:
        payment_transaction.status = PaymentTransaction.Status.FAILED
        payment_transaction.error_note = str(exc)
        payment_transaction.save(update_fields=["status", "error_note", "updated_at"])
        raise

    payment_transaction.provider_payment_id = str(response.get("payment_id", ""))
    payment_transaction.provider_status = str(response.get("payment_status", ""))
    payment_transaction.raw_response = response
    payment_transaction.status = PaymentTransaction.Status.SUCCESS
    payment_transaction.paid_at = timezone.now()
    payment_transaction.save(
        update_fields=[
            "provider_payment_id",
            "provider_status",
            "raw_response",
            "status",
            "paid_at",
            "updated_at",
        ]
    )

    subscription, storage = apply_plan_change(user=user, plan=plan)

    subscription.card_token = card_token
    subscription.save(update_fields=["card_token", "updated_at"])

    payment_transaction.subscription = subscription
    payment_transaction.save(update_fields=["subscription", "updated_at"])

    return subscription, storage
