from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from apps.core.api.v1.controllers.core import (
    ContactController,
    PlanController,
)
from apps.core.swagger import auto_schema


class ContactAPIView(APIView):
    permission_classes = [AllowAny]

    @auto_schema(
        controller_map={201: ContactController},
        tags=["Landing"],
        operation_description="Contact create",
    )
    def post(self, request, *args, **kwargs):
        return ContactController(request=request).execute()


class PlanAPIView(APIView):
    permission_classes = [AllowAny]

    @auto_schema(
        controller_map={200: PlanController},
        tags=["Landing"],
        operation_description="Price list",
    )
    def get(self, request, *args, **kwargs):
        return PlanController(request=request).execute()
