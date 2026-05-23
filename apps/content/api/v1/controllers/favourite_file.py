from rest_framework import status

from apps.content.api.v1.serializers.favourite_file import (
    FavouriteFileCreateSerializer,
    FavouriteFileListSerializer,
)
from apps.content.models import FavouriteFile
from apps.core.controllers.controllers import BaseController, BaseCRUDController
from apps.core.exceptions import ObjectNotFoundException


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


class FavouriteFileDeleteController(BaseController):
    def __init__(self, request, file_id):
        super().__init__(request)
        self.file_id = file_id

    def _execute(self, *args, **kwargs):
        favourite_file = FavouriteFile.objects.filter(
            user_id=self.request.user.id, file_id=self.file_id
        ).first()

        if not favourite_file:
            raise ObjectNotFoundException("Object not found")

        favourite_file.delete()

        return self.get_response_object(
            context={"request": self.request}, status_code=status.HTTP_204_NO_CONTENT
        )


class FavouriteFileAllController(BaseController):
    response_serializer_class = FavouriteFileListSerializer

    def _execute(self, *args, **kwargs):
        favourite_files = FavouriteFile.objects.filter(user=self.request.user)
        return self.get_response(
            favourite_files, many=True, context={"request": self.request}
        )
