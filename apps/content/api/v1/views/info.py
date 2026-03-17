from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.content.api.v1.controllers.info import InfoController, SelectionInfoController
from apps.content.api.v1.serializers.info import (
    InfoRequestSerializer,
    SelectionInfoRequestSerializer,
)
from apps.core.swagger import auto_schema



class InfoAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @auto_schema(
        request_body=InfoRequestSerializer,
        controller_map={200: InfoController},
        tags=["FileFolderInfo"],
        operation_description="Get info for a single file or folder.",
    )
    def post(self, request, *args, **kwargs):
        return InfoController(request=request).execute()


class SelectionInfoAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @auto_schema(
        request_body=SelectionInfoRequestSerializer,
        controller_map={200: SelectionInfoController},
        tags=["FileFolderInfo"],
        operation_description="Get aggregated info for selected files and folders.",
    )
    def post(self, request, *args, **kwargs):
        return SelectionInfoController(request=request).execute()