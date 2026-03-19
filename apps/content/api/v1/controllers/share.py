from django.db import transaction
from django.db.models import Count, Prefetch
from rest_framework import status
from rest_framework.response import Response

from apps.authentication.models import User
from apps.content.api.v1.filters.share import ShareRequestFilter
from apps.content.api.v1.serializers.files import FileSerializer
from apps.content.api.v1.serializers.folder import FolderSerializer
from apps.content.api.v1.serializers.share import (
    FileShareCreateSerializer,
    FileShareDeleteSerializer,
    FileShareSerializer,
    SharedByMeUserSerializer,
    SharedFileSerializer,
    SharedFolderSerializer,
    SharedWithMeUserSerializer,
    ShareRequestCheckPermissionOwnerSerializer,
    ShareRequestCheckPermissionSerializer,
    ShareRequestCreateSerializer,
    ShareRequestDetailSerializer,
    ShareRequestListSerializer,
    ShareRequestPermissionCreateSerializer,
    ShareRequestPermissionListSerializer,
    ShareRequestPermissionUpdateSerializer,
)
from apps.content.models import (
    File,
    FileShare,
    Folder,
    ShareRequest,
    ShareRequestItem,
    ShareRequestPermission,
)
from apps.core.controllers import BaseController, BaseCRUDController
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

        phone_numbers = serializer.validated_data.get("phone_numbers", [])
        file_ids = serializer.validated_data.get("file_ids", [])
        folder_ids = serializer.validated_data.get("folder_ids", [])

        shared_with_users = list(User.objects.filter(phone_number__in=phone_numbers))
        files = list(File.objects.filter(id__in=file_ids, owner=self.request.user))
        folders = list(
            Folder.objects.filter(id__in=folder_ids, owner=self.request.user)
        )

        existing_numbers = {user.phone_number for user in shared_with_users}
        missing_numbers = set(phone_numbers) - existing_numbers
        if missing_numbers:
            raise ObjectNotFoundException(
                message=f"Users not found for numbers: {', '.join(missing_numbers)}",
                message_key="user_not_found",
            )

        if self.request.user in shared_with_users:
            raise ValidationError(
                message="You cannot share with yourself",
                message_key="cannot_share_with_yourself",
            )

        found_file_ids = {file.id for file in files}
        missing_files = set(file_ids) - found_file_ids
        if missing_files:
            raise ObjectNotFoundException(
                message=f"Files not found: {missing_files}",
                message_key="file_not_found",
            )

        found_folder_ids = {folder.id for folder in folders}
        missing_folders = set(folder_ids) - found_folder_ids
        if missing_folders:
            raise ObjectNotFoundException(
                message=f"Folders not found: {missing_folders}",
                message_key="folder_not_found",
            )

        FileShare.objects.bulk_create(
            [
                FileShare(owner=self.request.user, shared_with=user, file=file)
                for user in shared_with_users
                for file in files
            ]
            + [
                FileShare(owner=self.request.user, shared_with=user, folder=folder)
                for user in shared_with_users
                for folder in folders
            ],
            ignore_conflicts=True,
            batch_size=500,
        )

        return Response(
            data={"message": "Files and folders shared successfully"},
            status=status.HTTP_201_CREATED,
        )

    def get(self, *args, **kwargs):
        owner_shares = FileShare.objects.filter(owner=self.request.user).select_related(
            "shared_with"
        )

        shared_files = (
            File.objects.filter(shares__owner=self.request.user)
            .select_related("owner")
            .prefetch_related(
                Prefetch("shares", queryset=owner_shares, to_attr="owner_shares")
            )
            .distinct()
        )

        shared_folders = (
            Folder.objects.filter(shares__owner=self.request.user)
            .select_related("owner")
            .prefetch_related(
                Prefetch("shares", queryset=owner_shares, to_attr="owner_shares")
            )
            .distinct()
        )

        return self.get_mixed_paginated_response(
            folders=shared_folders,
            files=shared_files,
            folder_serializer_class=SharedFolderSerializer,
            file_serializer_class=SharedFileSerializer,
            context={"request": self.request},
        )

    def _delete_by_phone_media(self, shared_with_users, file_ids, folder_ids):
        if file_ids:
            FileShare.objects.filter(
                owner=self.request.user,
                shared_with__in=shared_with_users,
                file_id__in=file_ids,
            ).delete()

        if folder_ids:
            FileShare.objects.filter(
                owner=self.request.user,
                shared_with__in=shared_with_users,
                folder_id__in=folder_ids,
            ).delete()

    def _delete_by_phone(self, shared_with_users):
        FileShare.objects.filter(
            owner=self.request.user, shared_with__in=shared_with_users
        ).delete()

    def _delete_by_media(self, file_ids, folder_ids):
        if file_ids:
            FileShare.objects.filter(
                owner=self.request.user,
                file_id__in=file_ids,
            ).delete()

        if folder_ids:
            FileShare.objects.filter(
                owner=self.request.user,
                folder_id__in=folder_ids,
            ).delete()

    def delete(self, *args, **kwargs):
        serializer = FileShareDeleteSerializer(data=self.request.data)
        serializer.is_valid(raise_exception=True)

        phone_numbers = serializer.validated_data.get("phone_numbers", [])
        file_ids = serializer.validated_data.get("file_ids", [])
        folder_ids = serializer.validated_data.get("folder_ids", [])

        shared_with_users = list(User.objects.filter(phone_number__in=phone_numbers))
        existing_numbers = {user.phone_number for user in shared_with_users}
        missing_numbers = set(phone_numbers) - existing_numbers
        if missing_numbers:
            raise ObjectNotFoundException(
                message=f"Users not found for numbers: {', '.join(missing_numbers)}",
                message_key="user_not_found",
            )

        if not file_ids and not folder_ids:
            self._delete_by_phone(shared_with_users)

        elif file_ids or folder_ids:
            self._delete_by_phone_media(shared_with_users, file_ids, folder_ids)

        if not phone_numbers and (file_ids or folder_ids):
            self._delete_by_media(file_ids, folder_ids)

        return Response(
            data={"message": "Files and folders unshared successfully"},
            status=status.HTTP_204_NO_CONTENT,
        )


class SharedByMeController(BaseCRUDController):
    response_serializer_class = SharedByMeUserSerializer

    def get(self, *args, **kwargs):
        results = (
            User.objects.filter(shared_with_me__owner=self.request.user)
            .annotate(shared_count=Count("shared_with_me"))
            .order_by("-shared_count")
        )
        return self.get_paginated_response(
            results,
            context={"request": self.request},
        )


class SharedWithMeController(BaseCRUDController):
    response_serializer_class = SharedWithMeUserSerializer

    def get(self, *args, **kwargs):
        results = (
            User.objects.filter(shared_by_me__shared_with=self.request.user)
            .annotate(shared_count=Count("shared_by_me"))
            .order_by("-shared_count")
        )
        return self.get_paginated_response(
            results,
            context={"request": self.request},
        )


class SharedByMeFoldersController(BaseController):
    def __init__(self, request, folder_id):
        super().__init__(request)
        self.folder_id = folder_id

    def _execute(self, *args, **kwargs):
        folder = Folder.objects.filter(
            id=self.folder_id, owner=self.request.user
        ).first()
        if not folder:
            raise ObjectNotFoundException(
                message="Folder not found",
                message_key="folder_not_found",
            )

        shared_folder_ids = FileShare.objects.filter(
            owner=self.request.user, folder__isnull=False
        ).values_list("folder_id", flat=True)

        has_folder_access = folder.has_ancestor_in(shared_folder_ids)

        if not has_folder_access:
            raise PermissionDeniedException(
                message="You don't have access to this folder",
                message_key="no_folder_access",
            )

        return self.get_mixed_paginated_response(
            folders=folder.children.all(),
            files=folder.folder_files.all(),
            folder_serializer_class=SharedFolderSerializer,
            file_serializer_class=SharedFileSerializer,
            context={"request": self.request},
        )


class SharedByMeUserFilesController(BaseCRUDController):
    def __init__(self, request, user_id, folder_id=None):
        super().__init__(request)
        self.user_id = user_id
        self.folder_id = folder_id

    def get(self, *args, **kwargs):
        shared_with = User.objects.filter(id=self.user_id).first()
        if not shared_with:
            raise ObjectNotFoundException(
                message="User not found",
                message_key="user_not_found",
            )

        has_access = FileShare.objects.filter(
            owner=self.request.user, shared_with=shared_with
        )

        if not has_access:
            raise PermissionDeniedException(
                message="You don't have access to this user's files",
                message_key="no_access",
            )
        if self.folder_id:
            folder = Folder.objects.filter(
                id=self.folder_id, owner=self.request.user
            ).first()
            if not folder:
                raise ObjectNotFoundException(
                    message="Folder not found",
                    message_key="folder_not_found",
                )

            shared_folder_ids = FileShare.objects.filter(
                owner=self.request.user, shared_with=shared_with, folder__isnull=False
            ).values_list("folder_id", flat=True)

            has_folder_access = folder.has_ancestor_in(shared_folder_ids)

            if not has_folder_access:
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
            owner=self.request.user, shared_with=shared_with, file__isnull=False
        ).values_list("file_id", flat=True)

        shared_folder_ids = FileShare.objects.filter(
            owner=self.request.user, shared_with=shared_with, folder__isnull=False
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

            has_folder_access = folder.has_ancestor_in(shared_folder_ids)

            if not has_folder_access:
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


class ShareRequestCreateListController(BaseCRUDController):
    response_serializer_class = ShareRequestListSerializer
    serializer_class = ShareRequestCreateSerializer

    @transaction.atomic
    def post(self, *args, **kwargs):
        serializer = self.serializer_class(data=self.request.data)
        serializer.is_valid(raise_exception=True)

        name = serializer.validated_data.get("name", "Not given")
        files = serializer.validated_data.get("files", [])
        folders = serializer.validated_data.get("folders", [])

        owner = None

        file = File.objects.filter(id=files[0]).first() if files else None
        folder = Folder.objects.filter(id=folders[0]).first() if folders else None

        owner = (file or folder) and (file or folder).owner

        if not owner:
            raise ObjectNotFoundException("Owner not found")

        share_request = ShareRequest.objects.create(
            name=name,
            owner=owner,
        )

        for file in files:
            ShareRequestItem.objects.create(request=share_request, file_id=file)

        for folder in folders:
            ShareRequestItem.objects.create(request=share_request, folder_id=folder)

        return self.get_response_object(
            share_request, context={"request": self.request}
        )

    def get(self, *args, **kwargs):
        share_requests = ShareRequest.objects.filter(owner=self.request.user)
        share_requests = ShareRequestFilter(
            self.request.query_params,
            queryset=share_requests,
        ).qs
        return self.get_paginated_response(
            share_requests, context={"request": self.request}
        )


class ShareRequestPermissionUpdateController(BaseController):
    response_serializer_class = ShareRequestPermissionListSerializer
    serializer_class = ShareRequestPermissionUpdateSerializer

    def __init__(self, request, share_request):
        super().__init__(request)
        self.share_request = share_request

    def _execute(self, *args, **kwargs):
        serializer = self.serializer_class(
            data=self.request.data,
            instance=self.share_request,
            partial=True,
            context={"request": self.request},
        )
        serializer.is_valid(raise_exception=True)
        share_request = serializer.save()

        if share_request.status == "approved":
            for item in share_request.request.items.all():
                FileShare.objects.get_or_create(
                    owner=share_request.request.owner,
                    shared_with=share_request.requester,
                    file=item.file,
                    folder=item.folder,
                )

        return self.get_response_object(
            share_request, context={"request": self.request}
        )


class ShareRequestPermissionCreateController(BaseController):
    response_serializer_class = ShareRequestPermissionListSerializer
    serializer_class = ShareRequestPermissionCreateSerializer

    def _execute(self, *args, **kwargs):
        serializer = self.serializer_class(
            data=self.request.data,
            context={"request": self.request},
        )
        serializer.is_valid(raise_exception=True)
        share_request = serializer.save()
        return self.get_response_object(
            share_request, context={"request": self.request}
        )


class ShareRequestDetailController(BaseController):
    response_serializer_class = ShareRequestDetailSerializer

    def __init__(self, request, share_request):
        super().__init__(request)
        self.share_request = share_request

    def _execute(self, *args, **kwargs):
        return self.get_response_object(
            self.share_request, context={"request": self.request}
        )


class ShareRequestCheckPermissionController(BaseController):
    response_serializer_class = ShareRequestCheckPermissionOwnerSerializer
    serializer_class = ShareRequestCheckPermissionSerializer

    def _execute(self, *args, **kwargs):
        serializer = self.serializer_class(
            data=self.request.data,
            context={"request": self.request},
        )
        serializer.is_valid(raise_exception=True)
        link = serializer.validated_data.get("link")
        share_request = ShareRequest.objects.filter(link=link).first()

        if not share_request:
            raise ObjectNotFoundException("Share request not found.")

        is_owner = share_request.owner == self.request.user

        has_permission = (
            is_owner
            or ShareRequestPermission.objects.filter(
                request=share_request,
                requester=self.request.user,
                status=ShareRequestPermission.Status.APPROVED,
            ).exists()
        )

        if not has_permission:
            raise PermissionDeniedException(
                "You do not have approved access to this share request."
            )
        return self.get_response_object(
            share_request, context={"request": self.request}
        )
