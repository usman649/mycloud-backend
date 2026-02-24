from rest_framework.permissions import IsAuthenticated

from apps.content.api.v1.controllers.folder import FolderBreadcrumbController
from apps.content.models import Folder
from apps.core.core import APIViewObject
from apps.core.swagger import auto_schema


class FolderBreadcrumbAPIView(APIViewObject):
    permission_classes = [IsAuthenticated]
    model = Folder
    lookup_field = "id"

    @auto_schema(
        controller_map={201: FolderBreadcrumbController},
        tags=["Folder"],
        operation_description="Folder breadcrumb",
    )
    def get(self, request, *args, **kwargs):
        return FolderBreadcrumbController(
            request=request, folder_object=self.get_object()
        ).execute()
