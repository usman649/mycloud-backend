from django.db import transaction
from django.utils import timezone

from apps.core.exceptions import PaymentException
from apps.payment.client import ClickClient
from apps.payment.models import UserCardToken
from apps.storage.models import Subscription


@transaction.atomic
def add_card(*, user, card_number, expire_date):
    client = ClickClient()
    response = client.create_card_token(
        card_number=card_number,
        expire_date=expire_date,
        temporary=0,
    )

    card_token = UserCardToken.objects.create(
        user=user,
        token=response.get("card_token", ""),
        phone_number=response.get("phone_number", ""),
        status=UserCardToken.Status.PENDING,
        is_default=False,
    )
    return card_token


@transaction.atomic
def verify_card(*, card_token, sms_code):
    client = ClickClient()
    response = client.verify_card_token(
        card_token=card_token.token,
        sms_code=sms_code,
    )
    card_token.masked_card_number = response.get("card_number", "")
    card_token.status = UserCardToken.Status.VERIFIED
    card_token.verified_at = timezone.now()

    has_default = (
        UserCardToken.objects.filter(
            user=card_token.user,
            status=UserCardToken.Status.VERIFIED,
            is_default=True,
        )
        .exclude(id=card_token.id)
        .exists()
    )

    if not has_default:
        card_token.is_default = True

    card_token.save(
        update_fields=[
            "masked_card_number",
            "status",
            "verified_at",
            "is_default",
            "updated_at",
        ]
    )
    return card_token


@transaction.atomic
def set_default_card(*, user, card_token):
    if card_token.user_id != user.id:
        raise PaymentException(
            message="Card not found.",
            message_key="card_not_found",
        )

    if card_token.status != UserCardToken.Status.VERIFIED:
        raise PaymentException(
            message="Only verified card can be default.",
            message_key="card_not_verified",
        )

    UserCardToken.objects.filter(user=user, is_default=True).update(is_default=False)

    card_token.is_default = True
    card_token.save(update_fields=["is_default", "updated_at"])

    return card_token


@transaction.atomic
def delete_card(*, user, card_token):
    if card_token.user_id != user.id:
        raise PaymentException(
            message="Card not found.",
            message_key="card_not_found",
        )

    client = ClickClient()
    client.delete_card_token(card_token=card_token.token)

    old_default = card_token.is_default

    card_token.status = UserCardToken.Status.DELETED
    card_token.is_default = False
    card_token.deleted_at = timezone.now()
    card_token.save(update_fields=["status", "is_default", "deleted_at", "updated_at"])

    next_default = None
    if old_default:
        next_default = (
            UserCardToken.objects.filter(
                user=user,
                status=UserCardToken.Status.VERIFIED,
            )
            .exclude(id=card_token.id)
            .order_by("-id")
            .first()
        )

        if next_default:
            next_default.is_default = True
            next_default.save(update_fields=["is_default", "updated_at"])

    subscription = Subscription.objects.filter(
        user=user,
        card_token=card_token,
    ).first()

    if subscription:
        subscription.card_token = next_default
        subscription.save(update_fields=["card_token", "updated_at"])

    return card_token
