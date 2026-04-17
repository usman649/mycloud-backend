from django.db.models import Q, Sum
from django.db.models.functions import Coalesce

from apps.content.api.v1.serializers.files import FileInfoSerializer
from apps.content.api.v1.serializers.folder import FolderInfoSerializer
from apps.content.api.v1.serializers.info import (
    InfoRequestSerializer,
    SelectionInfoRequestSerializer,
    SelectionInfoSerializer,
)
from apps.content.models import File, Folder
from apps.core.controllers import BaseController
from apps.core.exceptions import ObjectNotFoundException


class InfoController(BaseController):
    def _execute(self, *args, **kwargs):
        object_id, object_type = self._validate_info_request_data()

        if object_type == "file":
            self.response_serializer_class = FileInfoSerializer
            data = self._build_file_info(object_id)
        else:
            self.response_serializer_class = FolderInfoSerializer
            data = self._build_folder_info(object_id)

        return self.get_response_object(obj=data, context={"request": self.request})

    def _validate_info_request_data(self):
        serializer = InfoRequestSerializer(data=self.request.data)
        serializer.is_valid(raise_exception=True)

        return (
            serializer.validated_data["id"],
            serializer.validated_data["type"],
        )

    def _build_file_info(self, object_id):
        file_obj = File.objects.filter(
            id=object_id,
            owner=self.request.user,
        ).first()

        if not file_obj:
            raise ObjectNotFoundException(message="File not found.")

        return {
            "name": file_obj.name,
            "size": file_obj.size,
            "created_at": file_obj.created_at,
            "captured_at": file_obj.captured_at,
        }

    def _build_folder_info(self, object_id):
        folder_obj = Folder.objects.filter(
            id=object_id,
            owner=self.request.user,
        ).first()

        if not folder_obj:
            raise ObjectNotFoundException(message="Folder not found.")

        subtree_folders = Folder.objects.filter(
            owner=self.request.user,
            tree_path__startswith=folder_obj.tree_path,
        )

        subtree_files = File.objects.filter(
            owner=self.request.user,
            folder__in=subtree_folders,
        )

        total_size = subtree_files.aggregate(total_size=Coalesce(Sum("size"), 0))[
            "total_size"
        ]

        return {
            "name": folder_obj.name,
            "total_size": total_size,
            "file_count": subtree_files.count(),
            "folder_count": subtree_folders.exclude(id=folder_obj.id).count(),
            "created_at": folder_obj.created_at,
        }


class SelectionInfoController(BaseController):
    response_serializer_class = SelectionInfoSerializer

    def _execute(self, *args, **kwargs):
        file_ids, folder_ids = self._validate_selection_request_data()
        data = self._build_selection_info(file_ids=file_ids, folder_ids=folder_ids)
        return self.get_response_object(obj=data, context={"request": self.request})

    def _validate_selection_request_data(self):
        serializer = SelectionInfoRequestSerializer(data=self.request.data)
        serializer.is_valid(raise_exception=True)

        return (
            serializer.validated_data.get("file_ids", []),
            serializer.validated_data.get("folder_ids", []),
        )

    def _build_selection_info(self, *, file_ids, folder_ids):
        selected_files = self._get_selected_files(file_ids)
        selected_folders = self._get_selected_folders(folder_ids)

        selected_folder_tree = self._get_selected_folder_tree(selected_folders)
        files_in_selected_folders = self._get_files_in_folders(selected_folder_tree)

        direct_files_total_size = selected_files.aggregate(
            total_size=Coalesce(Sum("size"), 0)
        )["total_size"]

        nested_files_total_size = files_in_selected_folders.aggregate(
            total_size=Coalesce(Sum("size"), 0)
        )["total_size"]

        return {
            "total_size": direct_files_total_size + nested_files_total_size,
            "file_count": selected_files.count() + files_in_selected_folders.count(),
            "folder_count": selected_folder_tree.count(),
        }

    def _get_selected_files(self, file_ids):
        return File.objects.filter(
            id__in=file_ids,
            owner=self.request.user,
        )

    def _get_selected_folders(self, folder_ids):
        return Folder.objects.filter(
            id__in=folder_ids,
            owner=self.request.user,
        )

    def _get_selected_folder_tree(self, selected_folders):
        folder_paths = list(selected_folders.values_list("tree_path", flat=True))

        if not folder_paths:
            return Folder.objects.none()

        query = Q()
        for path in folder_paths:
            query |= Q(tree_path__startswith=path)

        return Folder.objects.filter(
            query,
            owner=self.request.user,
        )

    def _get_files_in_folders(self, folders):
        return File.objects.filter(
            folder__in=folders,
            owner=self.request.user,
        )
