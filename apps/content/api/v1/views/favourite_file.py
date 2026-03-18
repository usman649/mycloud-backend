from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.content.api.v1.controllers.favourite_file import (
    FavouriteFileAllController,
    FavouriteFileCreateListController,
    FavouriteFileDeleteController,
)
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


class FavouriteFileDeleteAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @auto_schema(
        controller_map={204: FavouriteFileDeleteController},
        tags=["FavouriteFolder"],
        operation_description="Favourite file delete",
    )
    def delete(self, request, *args, **kwargs):
        return FavouriteFileDeleteController(
            request=request, file_id=self.kwargs.get("pk")
        ).execute()


class FavouriteFileAllAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @auto_schema(
        controller_map={200: FavouriteFileAllController},
        tags=["FavouriteFolder"],
        operation_description="Favourite file all",
    )
    def get(self, request, *args, **kwargs):
        return FavouriteFileAllController(request=request).execute()
