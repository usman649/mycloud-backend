from apps.core.controllers.controllers import BaseController
from apps.core.exceptions import SubscriptionError, ValidationError
from apps.storage.api.v1.business_logic.subscription import (
    get_current_user_subscription_info,
    upgrade_user_plan,
)
from apps.storage.api.v1.serializers.subscription import (
    CurrentSubscriptionResponseSerializer,
    UpgradePlanRequestSerializer,
    UpgradePlanResponseSerializer,
)
from apps.storage.models import Plan


class UpgradePlanController(BaseController):
    request_serializer_class = UpgradePlanRequestSerializer
    response_serializer_class = UpgradePlanResponseSerializer

    def _execute(self, *args, **kwargs):
        serializer = self.request_serializer_class(data=self.request.data)
        serializer.is_valid(raise_exception=True)

        plan_id = serializer.validated_data["plan_id"]

        try:
            plan = Plan.objects.get(id=plan_id, is_active=True)
        except Plan.DoesNotExist as e:
            raise ValidationError(
                message="Plan not found", message_key="plan_not_found"
            ) from e

        try:
            subscription, storage = upgrade_user_plan(
                user=self.request.user,
                plan=plan,
            )
        except SubscriptionError as e:
            raise ValidationError(
                message="Upgrade failed",
                message_key="upgrade_failed",
            ) from e

        return self.get_response_object(
            {
                "message": "Plan upgraded successfully.",
                "subscription_id": subscription.id,
                "plan_id": plan.id,
                "plan_name": plan.name,
                "billing_period": plan.billing_period,
                "storage_limit": storage.storage_limit,
                "used_storage": storage.used_storage,
                "available_storage": storage.available_storage,
                "starts_at": subscription.starts_at,
                "ends_at": subscription.ends_at,
            }
        )


class CurrentSubscriptionController(BaseController):
    response_serializer_class = CurrentSubscriptionResponseSerializer

    def _execute(self, *args, **kwargs):
        data = get_current_user_subscription_info(self.request.user)
        return self.get_response_object(data)
