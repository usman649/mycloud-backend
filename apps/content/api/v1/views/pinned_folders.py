from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.content.api.v1.controllers.pinned_folders import (
    PinnedFoldersCreateListController,
    PinnedFoldersDeleteController,
)
from apps.core.swagger import auto_schema


class PinnedFoldersCreateListAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @auto_schema(
        controller_map={200: PinnedFoldersCreateListController},
        tags=["PinnedFolder"],
        operation_description="Pinned folders list",
    )
    def get(self, request, *args, **kwargs):
        return PinnedFoldersCreateListController(request=request).execute()

    @auto_schema(
        controller_map={200: PinnedFoldersCreateListController},
        tags=["PinnedFolder"],
        operation_description="Pinned folders create",
    )
    def post(self, request, *args, **kwargs):
        return PinnedFoldersCreateListController(request=request).execute()


class PinnedFoldersDeleteAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @auto_schema(
        controller_map={204: PinnedFoldersDeleteController},
        tags=["PinnedFolder"],
        operation_description="Pinned folders delete",
    )
    def delete(self, request, *args, **kwargs):
        return PinnedFoldersDeleteController(
            request=request, folder_id=kwargs.get("pk")
        ).execute()
