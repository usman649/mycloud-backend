from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.core.swagger import auto_schema
from apps.storage.api.v1.controllers.subscription import (
    CurrentSubscriptionController,
    UpgradePlanController,
)


class UpgradePlanAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @auto_schema(
        controller_map={200: UpgradePlanController},
        tags=["Subscription"],
        operation_description="Upgrade current user plan",
    )
    def post(self, request, *args, **kwargs):
        return UpgradePlanController(request=request).execute()


class CurrentSubscriptionAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @auto_schema(
        controller_map={200: CurrentSubscriptionController},
        tags=["Subscription"],
        operation_description="Get current subscription and storage information",
    )
    def get(self, request, *args, **kwargs):
        return CurrentSubscriptionController(request=request).execute()
