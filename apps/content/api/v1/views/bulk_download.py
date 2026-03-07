from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.content.api.v1.controllers.bulk_download import BulkDownloadController
from apps.content.api.v1.serializers.bulk_download import BulkDownloadRequestSerializer
from apps.core.swagger import auto_schema


class BulkDownloadAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @auto_schema(
        controller_map={200: BulkDownloadController},
        tags=["Content"],
        operation_description="Bulk download as a hierarchical ZIP file",
        request_body=BulkDownloadRequestSerializer,
    )
    def post(self, request, *args, **kwargs):
        return BulkDownloadController(request=request).execute()
