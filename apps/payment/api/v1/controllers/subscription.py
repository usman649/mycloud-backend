from apps.core.controllers.controllers import BaseController
from apps.core.exceptions import PlanException
from apps.payment.api.v1.business_logic.subscription import process_plan_change
from apps.payment.api.v1.serializers.subscription import (
    PurchasePlanRequestSerializer,
    PurchasePlanResponseSerializer,
)
from apps.storage.models import Plan


class PurchasePlanController(BaseController):
    response_serializer_class = PurchasePlanResponseSerializer

    def _execute(self, *args, **kwargs):
        serializer = PurchasePlanRequestSerializer(data=self.request.data)
        serializer.is_valid(raise_exception=True)

        validated_data = serializer.validated_data

        plan = self._get_plan(plan_id=validated_data.get("plan_id", 0))
        subscription, storage = process_plan_change(
            user=self.request.user,
            plan=plan,
        )

        data = {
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

        return self.get_response(
            obj=data,
            context={"request": self.request},
        )

    def _get_plan(self, *, plan_id):
        plan = Plan.objects.filter(
            id=plan_id,
            is_active=True,
        ).first()

        if plan:
            return plan

        raise PlanException(
            message="Plan not found.",
            message_key="plan_not_found",
        )
