from django.db.models import Count
from rest_framework import status
from rest_framework.response import Response

from apps.authentication.models import User
from apps.content.api.v1.serializers.files import FileSerializer
from apps.content.api.v1.serializers.folder import FolderSerializer
from apps.content.api.v1.serializers.share import (
    FileShareCreateSerializer,
    FileShareDeleteSerializer,
    FileShareSerializer,
    SharedWithMeUserSerializer,
)
from apps.content.models import File, FileShare, Folder
from apps.core.controllers import BaseCRUDController
from apps.core.exceptions import (
    ObjectNotFoundException,
    PermissionDeniedException,
    ValidationError,
)


class FileShareController(BaseCRUDController):
    serializer_class = FileShareCreateSerializer
    response_serializer_class = FileShareSerializer

    def post(self, *args, **kwargs):
        serializer = self.serializer_class(data=self.request.data)
        serializer.is_valid(raise_exception=True)

        phone_number = serializer.validated_data.get("phone_number")
        shared_with = User.objects.filter(phone_number=phone_number).first()
        if not shared_with:
            raise ObjectNotFoundException(
                message="User with this phone number not found",
                message_key="user_not_found",
            )

        if shared_with == self.request.user:
            raise ValidationError(
                message="You cannot share with yourself",
                message_key="cannot_share_with_yourself",
            )

        file_ids = serializer.validated_data.get("file_ids", [])
        folder_ids = serializer.validated_data.get("folder_ids", [])

        for file_id in file_ids:
            file = File.objects.filter(id=file_id, owner=self.request.user).first()
            if not file:
                raise ObjectNotFoundException(
                    message="File not found",
                    message_key="file_not_found",
                )

            shared_file = FileShare.objects.filter(
                owner=self.request.user,
                shared_with=shared_with,
                file=file,
            ).first()
            if shared_file:
                continue

            FileShare.objects.create(
                owner=self.request.user,
                shared_with=shared_with,
                file=file,
            )

        for folder_id in folder_ids:
            folder = Folder.objects.filter(
                id=folder_id, owner=self.request.user
            ).first()
            if not folder:
                raise ObjectNotFoundException(
                    message=f"Folder {folder_id} not found",
                    message_key="folder_not_found",
                )

            shared_folder = FileShare.objects.filter(
                owner=self.request.user,
                shared_with=shared_with,
                folder=folder,
            ).first()
            if shared_folder:
                continue

            FileShare.objects.create(
                owner=self.request.user,
                shared_with=shared_with,
                folder=folder,
            )

        return Response(
            data={"message": "Files and folders shared successfully"},
            status=status.HTTP_201_CREATED,
        )

    def get(self, *args, **kwargs):
        shares = FileShare.objects.filter(owner=self.request.user).select_related(
            "shared_with", "file", "folder"
        )
        return self.get_paginated_response(shares, context={"request": self.request})

    def delete(self, *args, **kwargs):
        serializer = FileShareDeleteSerializer(data=self.request.data)
        serializer.is_valid(raise_exception=True)

        phone_number = serializer.validated_data.get("phone_number")
        shared_with = User.objects.filter(phone_number=phone_number).first()
        if not shared_with:
            raise ObjectNotFoundException(
                message="User with this phone number not found",
                message_key="user_not_found",
            )

        file_ids = serializer.validated_data.get("file_ids", [])
        folder_ids = serializer.validated_data.get("folder_ids", [])

        if file_ids:
            FileShare.objects.filter(
                owner=self.request.user,
                shared_with=shared_with,
                file_id__in=file_ids,
            ).delete()

        if folder_ids:
            FileShare.objects.filter(
                owner=self.request.user,
                shared_with=shared_with,
                folder_id__in=folder_ids,
            ).delete()

        return Response(
            data={"message": "Files and folders shared successfully"},
            status=status.HTTP_204_NO_CONTENT,
        )


class SharedWithMeController(BaseCRUDController):
    response_serializer_class = SharedWithMeUserSerializer

    def get(self, *args, **kwargs):
        results = FileShare.objects.filter(shared_with=self.request.user).annotate(
            shared_count=Count("id")
        )
        return self.get_response(
            results,
            many=True,
            context={"request": self.request},
        )


class SharedUserFilesController(BaseCRUDController):
    def __init__(self, request, user_id, folder_id=None):
        super().__init__(request)
        self.user_id = user_id
        self.folder_id = folder_id

    def get(self, *args, **kwargs):
        owner = User.objects.filter(id=self.user_id).first()
        if not owner:
            raise ObjectNotFoundException(
                message="User not found",
                message_key="user_not_found",
            )

        has_access = FileShare.objects.filter(
            owner=owner, shared_with=self.request.user
        )

        if not has_access:
            raise PermissionDeniedException(
                message="You don't have access to this user's files",
                message_key="no_access",
            )
        if self.folder_id:
            folder = Folder.objects.filter(id=self.folder_id, owner=owner).first()
            if not folder:
                raise ObjectNotFoundException(
                    message="Folder not found",
                    message_key="folder_not_found",
                )

            shared_folder_ids = FileShare.objects.filter(
                owner=owner, shared_with=self.request.user, folder__isnull=False
            ).values_list("folder_id", flat=True)

            if folder.id not in shared_folder_ids:
                raise PermissionDeniedException(
                    message="You don't have access to this folder",
                    message_key="no_folder_access",
                )

            return self.get_mixed_paginated_response(
                folders=folder.children.all(),
                files=folder.folder_files.all(),
                folder_serializer_class=FolderSerializer,
                file_serializer_class=FileSerializer,
                context={"request": self.request},
            )

        shared_file_ids = FileShare.objects.filter(
            owner=owner, shared_with=self.request.user, file__isnull=False
        ).values_list("file_id", flat=True)

        shared_folder_ids = FileShare.objects.filter(
            owner=owner, shared_with=self.request.user, folder__isnull=False
        ).values_list("folder_id", flat=True)

        files = File.objects.filter(id__in=shared_file_ids)
        folders = Folder.objects.filter(id__in=shared_folder_ids)

        return self.get_mixed_paginated_response(
            folders=folders,
            files=files,
            folder_serializer_class=FolderSerializer,
            file_serializer_class=FileSerializer,
            context={"request": self.request},
        )
