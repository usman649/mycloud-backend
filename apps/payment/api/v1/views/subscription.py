from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.core.swagger import auto_schema
from apps.payment.api.v1.controllers.subscription import PurchasePlanController
from apps.payment.api.v1.serializers.subscription import PurchasePlanRequestSerializer


class PurchasePlanAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @auto_schema(
        request_body=PurchasePlanRequestSerializer,
        controller_map={200: PurchasePlanController},
        tags=["Payment"],
        operation_description="Purchase selected plan.",
    )
    def post(self, request, *args, **kwargs):
        return PurchasePlanController(request=request).execute()
