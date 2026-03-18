from django.db import transaction
from django.db.models import Exists, OuterRef, QuerySet
from rest_framework import status

from apps.content.api.v1.serializers.files import FileSerializer
from apps.content.api.v1.serializers.folder import (
    FolderCreateSerializer,
    FolderDetailSerializer,
    FolderFileDeleteSerializer,
    FolderFileMoveSerializer,
    FolderFileRenameSerializer,
    FolderListFilterSerializer,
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


class FolderListFilterMixin:
    filter_serializer_class = FolderListFilterSerializer

    def _get_filter_data(self) -> dict:
        serializer = self.filter_serializer_class(data=self.request.query_params)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data

    def _annotate_is_favourite(self, queryset):
        return queryset.annotate(
            is_favourite=Exists(
                FavouriteFile.objects.filter(
                    user=self.request.user,
                    file=OuterRef("pk"),
                )
            )
        )

    def _apply_search_filter(self, folders, files, search):
        if not search:
            return folders, files

        folders = folders.filter(name__icontains=search)
        files = files.filter(name__icontains=search)
        return folders, files

    def _apply_type_filter(self, folders, files, file_type):
        if file_type == "image":
            folders = folders.none()
            files = files.filter(mime_type__startswith="image/")
        elif file_type == "video":
            folders = folders.none()
            files = files.filter(mime_type__startswith="video/")

        return folders, files

    def _apply_date_filter(self, folders, files, start_date=None, end_date=None):
        if start_date:
            folders = folders.filter(created_at__date__gte=start_date)
            files = files.filter(created_at__date__gte=start_date)

        if end_date:
            folders = folders.filter(created_at__date__lte=end_date)
            files = files.filter(created_at__date__lte=end_date)

        return folders, files

    def _apply_common_filters(self, folders, files, filters):
        search = filters.get("search")
        file_type = filters.get("type", "all")
        start_date = filters.get("start_date")
        end_date = filters.get("end_date")

        folders, files = self._apply_search_filter(folders, files, search)
        folders, files = self._apply_type_filter(folders, files, file_type)
        folders, files = self._apply_date_filter(
            folders=folders,
            files=files,
            start_date=start_date,
            end_date=end_date,
        )

        return folders, files


class FolderBreadcrumbController(BaseCRUDController):
    response_serializer_class = FolderDetailSerializer

    def __init__(self, request, folder_object):
        self.folder_object = folder_object
        self.request = request

    def _execute(self, *args, **kwargs):
        return self.get_response_object(
            self.folder_object, context={"request": self.request}
        )


class FolderCreateListController(FolderListFilterMixin, BaseCRUDController):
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

    def _get_root_folders(self) -> QuerySet:
        return Folder.objects.filter(
            owner=self.request.user,
            parent__isnull=True,
        ).order_by("-created_at")

    def _get_root_files(self) -> QuerySet:
        queryset = File.objects.filter(
            owner=self.request.user,
            folder__isnull=True,
            upload_status=File.UploadStatus.COMPLETED,
        ).order_by("-created_at")

        return self._annotate_is_favourite(queryset)

    def get(self, *args, **kwargs):
        filters = self._get_filter_data()

        folders = self._get_root_folders()
        files = self._get_root_files()

        folders, files = self._apply_common_filters(
            folders=folders,
            files=files,
            filters=filters,
        )

        return self.get_mixed_paginated_response(
            folders=folders,
            files=files,
            folder_serializer_class=FolderSerializer,
            file_serializer_class=FileSerializer,
            context={"request": self.request},
        )


class FolderDetailController(FolderListFilterMixin, BaseCRUDController):
    def __init__(self, request, folder_object):
        super().__init__(request)
        self.folder_object = folder_object

    def _get_child_folders(self) -> QuerySet:
        return self.folder_object.children.all().order_by("-created_at")

    def _get_child_files(self) -> QuerySet:
        queryset = self.folder_object.folder_files.filter(
            upload_status=File.UploadStatus.COMPLETED,
        ).order_by("-created_at")

        return self._annotate_is_favourite(queryset)

    def get(self, *args, **kwargs):
        filters = self._get_filter_data()

        folders = self._get_child_folders()
        files = self._get_child_files()

        folders, files = self._apply_common_filters(
            folders=folders,
            files=files,
            filters=filters,
        )

        return self.get_mixed_paginated_response(
            folders=folders,
            files=files,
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
