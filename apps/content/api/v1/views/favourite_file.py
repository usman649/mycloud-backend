from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.content.api.v1.controllers.favourite_file import (
    FavouriteFileCreateListController,
    FavouriteFileDeleteController,
)
from apps.content.models import FavouriteFile
from apps.core.core import APIViewObject
from apps.core.swagger import auto_schema


class FavouriteFileCreateListAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @auto_schema(
        controller_map={201: FavouriteFileCreateListController},
        tags=["FavouriteFolder"],
        operation_description="Favourite file create",
    )
    def post(self, request, *args, **kwargs):
        return FavouriteFileCreateListController(request=request).execute()

    @auto_schema(
        controller_map={200: FavouriteFileCreateListController},
        tags=["FavouriteFolder"],
        operation_description="Favourite file list",
    )
    def get(self, request, *args, **kwargs):
        return FavouriteFileCreateListController(request=request).execute()


class FavouriteFileDeleteAPIView(APIViewObject):
    permission_classes = [IsAuthenticated]
    model = FavouriteFile
    lookup_field = "id"

    @auto_schema(
        controller_map={204: FavouriteFileDeleteController},
        tags=["FavouriteFolder"],
        operation_description="Favourite file delete",
    )
    def delete(self, request, *args, **kwargs):
        return FavouriteFileDeleteController(
            request=request, favourite_file_object=self.get_object()
        ).execute()
