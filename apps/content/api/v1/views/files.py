from drf_yasg import openapi
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView

from apps.content.api.v1.controllers.files import (
    FileDownloadController,
    FilePreviewController,
    FilesCheckDuplicateController,
    GalleryController,
    RecentFilesController,
    TusWebhookController,
)
from apps.content.models import File
from apps.core.core import APIViewObject
from apps.core.swagger import auto_schema


class TusWebhookView(APIView):
    permission_classes = [AllowAny]

    @auto_schema(
        controller_map={200: TusWebhookController},
        tags=["File"],
        operation_description="Webhook endpoint for tusd to notify about upload events."
        "This endpoint will be called by tusd when an upload is created, completed,"
        " or terminated. "
        "We will handle these events to update our File records accordingly.",
    )
    def post(self, request, *args, **kwargs):
        return TusWebhookController(request=request).execute()


class FileDownloadView(APIViewObject):
    permission_classes = [IsAuthenticated]
    model = File
    lookup_field = "pk"

    @auto_schema(
        controller_map={200: FileDownloadController},
        tags=["File"],
        operation_description="Endpoint to download a file. "
        "The file will be streamed from MinIO to the client. ",
    )
    def get(self, request, *args, **kwargs):
        return FileDownloadController(
            request=request, file_obj=self.get_object()
        ).execute()


class FilePreviewView(APIViewObject):
    permission_classes = [IsAuthenticated]
    model = File
    lookup_field = "pk"

    @auto_schema(
        controller_map={200: FilePreviewController},
        tags=["File"],
        operation_description="Endpoint to preview a meida file. "
        "The file will be streamed from MinIO to the client. ",
    )
    def get(self, request, *args, **kwargs):
        return FilePreviewController(
            request=request, file_obj=self.get_object()
        ).execute()


class RecentFilesAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @auto_schema(
        controller_map={200: RecentFilesController},
        tags=["File"],
        operation_description="Recent files",
        manual_parameters=[
            openapi.Parameter(
                name="size",
                in_=openapi.IN_QUERY,
                description="Quantity of recent files",
                type=openapi.TYPE_INTEGER,
            ),
        ],
    )
    def get(self, request, *args, **kwargs):
        return RecentFilesController(request=request).execute()


class GalleryAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @auto_schema(
        controller_map={200: GalleryController},
        tags=["File"],
        operation_description="Taking files by captured date.",
    )
    def get(self, request, *args, **kwargs):
        return GalleryController(request=request).execute()


class FilesCheckDuplicateAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @auto_schema(
        controller_map={200: FilesCheckDuplicateController},
        tags=["File"],
        operation_description="API to check for duplicates files",
    )
    def post(self, request, *args, **kwargs):
        return FilesCheckDuplicateController(request=request).execute()
