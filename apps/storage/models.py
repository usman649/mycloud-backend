from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.abstraction.base_model import CreatedUpdatedAbstractModel


class UserStorage(CreatedUpdatedAbstractModel):
    user = models.OneToOneField(
        "authentication.User",
        on_delete=models.CASCADE,
        related_name="storage",
    )
    current_plan = models.ForeignKey(
        "storage.Plan",
        on_delete=models.PROTECT,
        related_name="user_storages",
        null=True,
        blank=True,
    )
    storage_limit = models.BigIntegerField(default=10 * 1024**3)
    used_storage = models.BigIntegerField(default=0)

    def __str__(self):
        return f"{self.user} storage"

    @property
    def available_storage(self) -> int:
        return max(self.storage_limit - self.used_storage, 0)


class Plan(CreatedUpdatedAbstractModel):
    class BillingPeriod(models.TextChoices):
        FREE = "free", _("Free")
        MONTHLY = "monthly", _("Monthly")
        YEARLY = "yearly", _("Yearly")
        LIFETIME = "lifetime", _("Lifetime")

    name = models.CharField(max_length=500)
    price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    billing_period = models.CharField(
        choices=BillingPeriod.choices,
        max_length=20,
        default=BillingPeriod.FREE,
    )
    storage = models.BigIntegerField(default=0)
    is_popular = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.name} - {self.billing_period}"


class PlanItem(CreatedUpdatedAbstractModel):
    plan = models.ForeignKey(
        "storage.Plan", on_delete=models.CASCADE, related_name="items"
    )
    feature = models.CharField(max_length=500)
    is_available = models.BooleanField(default=False)

    def __str__(self):
        return self.feature


class Subscription(CreatedUpdatedAbstractModel):
    class Status(models.TextChoices):
        ACTIVE = "active", _("Active")
        PAST_DUE = "past_due", _("Past Due")
        EXPIRED = "expired", _("Expired")
        CANCELED = "canceled", _("Canceled")

    user = models.OneToOneField(
        "authentication.User",
        on_delete=models.CASCADE,
        related_name="subscription",
    )
    plan = models.ForeignKey(
        "storage.Plan",
        on_delete=models.PROTECT,
        related_name="subscriptions",
    )
    card_token = models.ForeignKey(
        "payment.UserCardToken",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="subscriptions",
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    auto_renew = models.BooleanField(default=False)
    starts_at = models.DateTimeField(default=timezone.now)
    ends_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f"{self.user} - {self.plan}"
