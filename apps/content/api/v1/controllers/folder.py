from django.db import transaction
from django.db.models import Exists, OuterRef
from rest_framework import status

from apps.content.api.v1.serializers.files import FileSerializer
from apps.content.api.v1.serializers.folder import (
    FolderCreateSerializer,
    FolderDetailSerializer,
    FolderFileDeleteSerializer,
    FolderFileMoveSerializer,
    FolderFileRenameSerializer,
    FolderSerializer,
)
from apps.content.models import FavouriteFile, File, Folder
from apps.core.controllers.controllers import BaseController, BaseCRUDController
from apps.core.exceptions import (
    FileNotFoundException,
    FolderCanNotBeMovedIntoItselfException,
    FolderNotFoundException,
    FolderNotMoveException,
    TypeShouldBeFolderOrFileException,
)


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
        files = File.objects.filter(
            owner=self.request.user,
            folder__isnull=True,
            upload_status=File.UploadStatus.COMPLETED,
        ).annotate(
            is_favourite=Exists(
                FavouriteFile.objects.filter(
                    user=self.request.user, file=OuterRef("pk")
                )
            )
        )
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
            files=self.folder_object.folder_files.all().annotate(
                is_favourite=Exists(
                    FavouriteFile.objects.filter(
                        user=self.request.user, file=OuterRef("pk")
                    )
                )
            ),
            folder_serializer_class=FolderSerializer,
            file_serializer_class=FileSerializer,
            context={"request": self.request},
        )


class FolderFileMoveController(BaseCRUDController):
    serializer_class = FolderFileMoveSerializer

    @transaction.atomic
    def patch(self, *args, **kwargs):
        serializer = self.serializer_class(data=self.request.data)
        serializer.is_valid(raise_exception=True)

        user = self.request.user
        data = serializer.validated_data

        target_folder_id = data.get("target_folder")
        file_ids = data.get("files", [])
        folder_ids = data.get("folders", [])

        if target_folder_id is not None:
            target_folder = Folder.objects.filter(
                id=target_folder_id, owner=user
            ).first()
            if not target_folder:
                raise FolderNotFoundException("Folder not found")
        else:
            target_folder = None

        File.objects.filter(id__in=file_ids, owner=user).update(folder=target_folder)

        folders = Folder.objects.filter(id__in=folder_ids, owner=user)

        for folder in folders:
            if target_folder and folder.id == target_folder.id:
                raise FolderCanNotBeMovedIntoItselfException(
                    "Folder can not be moved into itself"
                )

            if target_folder:
                parent = target_folder
                while parent:
                    if parent.id == folder.id:
                        raise FolderNotMoveException(
                            "Cannot move folder into its child"
                        )
                    parent = parent.parent

            folder.parent = target_folder
            folder.save(update_fields=["parent"])

        return self.get_response_object(
            status_code=status.HTTP_200_OK, context={"request": self.request}
        )


class FolderFileDeleteController(BaseCRUDController):
    serializer_class = FolderFileDeleteSerializer

    @transaction.atomic
    def delete(self, *args, **kwargs):
        serializer = self.serializer_class(data=self.request.data)
        serializer.is_valid(raise_exception=True)

        user = self.request.user
        data = serializer.validated_data

        file_ids = data.get("files", [])
        folder_ids = data.get("folders", [])

        File.objects.filter(id__in=file_ids, owner=user).delete()

        Folder.objects.filter(id__in=folder_ids, owner=user).delete()

        return self.get_response_object(
            status_code=status.HTTP_204_NO_CONTENT, context={"request": self.request}
        )


class FolderFileRenameController(BaseController):
    serializer_class = FolderFileRenameSerializer

    def _execute(self, *args, **kwargs):
        serializer = self.serializer_class(data=self.request.data)
        serializer.is_valid(raise_exception=True)

        user = self.request.user
        data = serializer.validated_data

        obj_id = data["id"]
        obj_type = data["type"]
        new_name = data["name"]

        if obj_type == "file":
            obj = File.objects.filter(id=obj_id, owner=user).first()

            if not obj:
                raise FileNotFoundException("File not found")
            self.response_serializer_class = FileSerializer

        elif obj_type == "folder":
            obj = Folder.objects.filter(id=obj_id, owner=user).first()

            if not obj:
                raise FolderNotFoundException("Folder not found")
            self.response_serializer_class = FolderSerializer
        else:
            raise TypeShouldBeFolderOrFileException("Type should be folder or file")

        obj.name = new_name
        obj.save(update_fields=["name"])

        return self.get_response_object(obj=obj, context={"request": self.request})
