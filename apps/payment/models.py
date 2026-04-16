from django.db import models
from django.utils.translation import gettext_lazy as _

from apps.core.models import CreatedUpdatedAbstractModel


class UserCardToken(CreatedUpdatedAbstractModel):
    class Status(models.TextChoices):
        PENDING = "pending", _("Pending")
        VERIFIED = "verified", _("Verified")
        DELETED = "deleted", _("Deleted")

    user = models.ForeignKey(
        "authentication.User",
        on_delete=models.CASCADE,
        related_name="card_tokens",
    )
    token = models.CharField(max_length=255, unique=True)
    masked_card_number = models.CharField(max_length=32, blank=True)
    phone_number = models.CharField(max_length=32, blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    is_default = models.BooleanField(default=False)
    verified_at = models.DateTimeField(null=True, blank=True)
    deleted_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.user} - {self.masked_card_number or self.token}"


class PaymentTransaction(CreatedUpdatedAbstractModel):
    class Type(models.TextChoices):
        INITIAL = "initial", _("Initial")
        RENEWAL = "renewal", _("Renewal")
        ONE_TIME = "one_time", _("One time")

    class Status(models.TextChoices):
        PENDING = "pending", _("Pending")
        SUCCESS = "success", _("Success")
        FAILED = "failed", _("Failed")
        UNKNOWN = "unknown", _("Unknown")

    user = models.ForeignKey(
        "authentication.User",
        on_delete=models.CASCADE,
        related_name="payment_transactions",
    )
    subscription = models.ForeignKey(
        "storage.Subscription",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payments",
    )
    plan = models.ForeignKey(
        "storage.Plan",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payment_transactions",
    )
    card_token = models.ForeignKey(
        "payment.UserCardToken",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="payment_transactions",
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    type = models.CharField(max_length=20, choices=Type.choices)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    merchant_trans_id = models.CharField(max_length=255, unique=True)
    provider_payment_id = models.CharField(max_length=255, blank=True)
    provider_status = models.CharField(max_length=50, blank=True)
    raw_response = models.JSONField(default=dict, blank=True)
    error_code = models.IntegerField(null=True, blank=True)
    error_note = models.TextField(blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.user} - {self.amount} - {self.status}"
