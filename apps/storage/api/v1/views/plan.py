from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from apps.core.swagger import auto_schema
from apps.storage.api.v1.controllers.plan import PlanController


class PlanAPIView(APIView):
    permission_classes = [AllowAny]

    @auto_schema(
        controller_map={200: PlanController},
        tags=["Landing"],
        operation_description="Price list",
    )
    def get(self, request, *args, **kwargs):
        return PlanController(request=request).execute()
