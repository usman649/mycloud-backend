from rest_framework import status

from apps.content.api.v1.serializers.folder import (
    FileSerializer,
    FolderCreateSerializer,
    FolderDetailSerializer,
    FolderSerializer,
)
from apps.content.models import File, Folder
from apps.core.controllers.controllers import BaseCRUDController


class FolderBreadcrumbController(BaseCRUDController):
    response_serializer_class = FolderDetailSerializer

    def __init__(self, request, folder_object):
        self.folder_object = folder_object
        self.request = request

    def _execute(self, *args, **kwargs):
        return self.get_response_object(
            self.folder_object, context={"request": self.request}
        )


class FolderCreateListController(BaseCRUDController):
    serializer_class = FolderCreateSerializer
    response_serializer_class = FolderSerializer

    def post(self, *args, **kwargs):
        serializer = self.serializer_class(data=self.request.data)
        serializer.is_valid(raise_exception=True)
        folder = serializer.save(owner=self.request.user)

        return self.get_response_object(
            folder,
            status_code=status.HTTP_201_CREATED,
            context={"request": self.request},
        )

    def get(self, *args, **kwargs):
        folders = Folder.objects.filter(owner=self.request.user, parent__isnull=True)
        files = File.objects.filter(owner=self.request.user, folder__isnull=True)
        return self.get_mixed_paginated_response(
            folders=folders,
            files=files,
            folder_serializer_class=FolderSerializer,
            file_serializer_class=FileSerializer,
            context={"request": self.request},
        )


class FolderDetailController(BaseCRUDController):
    def __init__(self, request, folder_object):
        super().__init__(request)
        self.folder_object = folder_object

    def get(self, *args, **kwargs):
        return self.get_mixed_paginated_response(
            folders=self.folder_object.children.all(),
            files=self.folder_object.folder_files.all(),
            folder_serializer_class=FolderSerializer,
            file_serializer_class=FileSerializer,
            context={"request": self.request},
        )
