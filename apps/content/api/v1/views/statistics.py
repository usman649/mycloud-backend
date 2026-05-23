from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated

from apps.core.swagger import auto_schema
from apps.content.api.v1.controllers.statistics import StatisticsController


class StatisticsAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @auto_schema(
        controller_map={200: StatisticsController},
        tags=["Statistics"],
        operation_description="Getting necessary statistics.",
    )
    def get(self, request):
        return StatisticsController(request=request).execute()
