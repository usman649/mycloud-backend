from rest_framework import status

from apps.content.api.v1.serializers.favourite_file import (
    FavouriteFileCreateSerializer,
    FavouriteFileListSerializer,
)
from apps.content.models import FavouriteFile
from apps.core.controllers.controllers import BaseCRUDController


class FavouriteFileCreateListController(BaseCRUDController):
    response_serializer_class = FavouriteFileListSerializer
    serializer_class = FavouriteFileCreateSerializer

    def post(self, *args, **kwargs):
        serializer = self.serializer_class(
            data=self.request.data, context={"request": self.request}
        )
        serializer.is_valid(raise_exception=True)
        favourite_file = serializer.save(user=self.request.user)

        return self.get_response_object(
            favourite_file,
            status_code=status.HTTP_201_CREATED,
            context={"request": self.request},
        )

    def get(self, *args, **kwargs):
        favourite_files = FavouriteFile.objects.filter(user=self.request.user)
        return self.get_paginated_response(
            favourite_files, context={"request": self.request}
        )


class FavouriteFileDeleteController(BaseCRUDController):
    def __init__(self, request, favourite_file_object):
        super().__init__(request)
        self.favourite_file_object = favourite_file_object

    def delete(self, *args, **kwargs):
        self.favourite_file_object.delete()

        return self.get_response_object(
            context={"request": self.request}, status_code=status.HTTP_204_NO_CONTENT
        )
