from rest_framework.views import APIView
from apps.core.swagger import auto_schema
from apps.core.api.v1.controllers.contact import (
    ContactController,
    PlanController,
)

class ContactAPIView(APIView):
    @auto_schema(
        controller_map={201:ContactController},
        tags=['Landing'],
        operation_description="Contact create",
    )
    def post(self, request, *args, **kwargs):
        return ContactController(request=request).execute()

class PlanAPIView(APIView):
    @auto_schema(
        controller_map={200:PlanController},
        tags=['Landing'],
        operation_description="Price list",
    )
    def get(self, request, *args, **kwargs):
        return PlanController(request=request).execute()