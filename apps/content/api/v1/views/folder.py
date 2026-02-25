from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.content.api.v1.controllers.folder import (
    FolderBreadcrumbController,
    FolderCreateListController,
    FolderDetailController,
)
from apps.content.models import Folder
from apps.core.core import APIViewObject
from apps.core.swagger import auto_schema


class FolderBreadcrumbAPIView(APIViewObject):
    permission_classes = [IsAuthenticated]
    model = Folder
    lookup_field = "id"

    @auto_schema(
        controller_map={200: FolderBreadcrumbController},
        tags=["Folder"],
        operation_description="Folder breadcrumb",
    )
    def get(self, request, *args, **kwargs):
        return FolderBreadcrumbController(
            request=request, folder_object=self.get_object()
        ).execute()


class FolderCreateListAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @auto_schema(
        controller_map={201: FolderCreateListController},
        tags=["Folder"],
        operation_description="Folder create",
    )
    def post(self, request, *args, **kwargs):
        return FolderCreateListController(request=request).execute()

    @auto_schema(
        controller_map={200: FolderCreateListController},
        tags=["Folder"],
        operation_description="Folder list",
    )
    def get(self, request, *args, **kwargs):
        return FolderCreateListController(request=request).execute()


class FolderDetailAPIView(APIViewObject):
    permission_classes = [IsAuthenticated]
    model = Folder
    lookup_field = "id"

    @auto_schema(
        controller_map={200: FolderDetailController},
        tags=["Folder"],
        operation_description="Folder detail",
    )
    def get(self, request, *args, **kwargs):
        return FolderDetailController(
            request=request, folder_object=self.get_object()
        ).execute()
