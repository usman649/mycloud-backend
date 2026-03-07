from datetime import timedelta

from django.conf import settings
from rest_framework_simplejwt.tokens import AccessToken

from apps.authentication.models import User
from apps.content.api.v1.serializers.files import (
    FileDownloadSerializer,
    FilePreviewSerializer,
    FileSerializer,
)
from apps.content.api.v1.tasks import generate_image_thumbnail, generate_video_thumbnail
from apps.content.minio_service import minio_client
from apps.content.models import File
from apps.core.controllers import BaseController, BaseCRUDController
from apps.core.exceptions import ObjectNotFoundException


class TusWebhookController(BaseController):
    def _get_user_from_metadata(self, metadata):
        auth = self.request.headers.get("Authorization", "")

        if not auth.startswith("Bearer "):
            return None

        try:
            token = auth.split(" ")[1]
            decoded = AccessToken(token)
            user_id = decoded["user_id"]
            return User.objects.get(id=user_id)
        except Exception:
            return None

    def _handle_pre_create(self, request, metadata, upload):
        user = self._get_user_from_metadata(metadata)

        if not user:
            return self.get_response_object(
                obj={"message": "Unauthorized"},
                status_code=401,
                context={"request": request},
            )

        size = int(upload.get("Size", 0))
        storage = user.storage

        if storage.used_storage + size > storage.storage_limit:
            return self.get_response_object(
                obj={"message": "Storage limit exceeded"},
                status_code=400,
                context={"request": request},
            )

        return self.get_response_object(
            obj={"message": "Authorized"},
            status_code=200,
            context={"request": request},
        )

    def _handle_post_create(self, tus_id, metadata, upload):
        user = self._get_user_from_metadata(metadata)

        File.objects.get_or_create(
            tus_id=tus_id,
            defaults={
                "name": metadata.get("filename", tus_id),
                "mime_type": metadata.get("filetype", ""),
                "size": upload.get("Size", 0),
                "upload_status": File.UploadStatus.PENDING,
                "owner": user,
                "folder_id": metadata.get("folder_id"),
            },
        )
        return self.get_response_object(
            obj={"message": "File record created."},
            status_code=200,
            context={"request": self.request},
        )

    def _handle_post_finish(self, tus_id, upload):
        storage = upload.get("Storage", {})
        minio_path = storage.get("Key")

        File.objects.filter(tus_id=tus_id).update(
            upload_status=File.UploadStatus.COMPLETED,
            minio_path=minio_path,
        )
        file = File.objects.filter(tus_id=tus_id).first()

        if not file:
            return ObjectNotFoundException("File not found")

        storage = file.owner.storage
        storage.used_storage += file.size
        storage.save()

        mime_type = file.mime_type

        if mime_type.startswith("video/"):
            generate_video_thumbnail.delay(str(file.id))
        elif mime_type.startswith("image/"):
            generate_image_thumbnail.delay(str(file.id))

        return self.get_response_object(
            obj={"message": "File upload completed."},
            status_code=200,
            context={"request": self.request},
        )

    def _handle_post_terminate(self, tus_id):
        File.objects.filter(tus_id=tus_id).update(
            upload_status=File.UploadStatus.FAILED
        )
        return self.get_response_object(
            obj={"message": "File upload terminated."},
            status_code=200,
            context={"request": self.request},
        )

    def _execute(self, *args, **kwargs):
        data = self.request.data

        hook_name = data.get("Type")
        event = data.get("Event", {})
        upload = event.get("Upload", {})
        tus_id = upload.get("ID")
        metadata = upload.get("MetaData", {})

        if hook_name == "pre-create":
            return self._handle_pre_create(self.request, metadata, upload)

        elif hook_name == "post-create":
            return self._handle_post_create(tus_id, metadata, upload)

        elif hook_name == "post-finish":
            return self._handle_post_finish(tus_id, upload)

        elif hook_name == "post-terminate":
            return self._handle_post_terminate(tus_id)

        return self.get_response_object(
            obj={"message": "Hook received."},
            status_code=200,
            context={"request": self.request},
        )


class FileDownloadController(BaseCRUDController):
    response_serializer_class = FileDownloadSerializer

    def __init__(self, request, file_obj: File):
        super().__init__(request)
        self.file_obj = file_obj

    def get(self, *args, **kwargs):
        file = File.objects.filter(id=self.file_obj.id).first()
        if not file:
            raise ObjectNotFoundException("File not found")

        if file.upload_status != File.UploadStatus.COMPLETED:
            raise ObjectNotFoundException("File upload is not completed yet")

        url = minio_client.presigned_get_object(
            bucket_name=settings.MINIO_BUCKET,
            object_name=file.minio_path,
            response_headers={
                "response-content-disposition": f'attachment; filename="{file.name}"'
            },
            expires=timedelta(hours=1),
        )

        return self.get_response_object(
            obj={
                "url": url,
                "name": file.name,
                "mime_type": file.mime_type,
                "size": file.size,
            },
            status_code=200,
            context={"request": self.request},
        )


class RecentFilesController(BaseController):
    response_serializer_class = FileSerializer

    def _execute(self, *args, **kwargs):
        size = int(self.request.query_params.get("size", 5))
        files = File.objects.filter(owner=self.request.user).order_by("-created_at")[
            :size
        ]
        return self.get_response(files, many=True, context={"request": self.request})


class FilePreviewController(BaseCRUDController):
    response_serializer_class = FilePreviewSerializer

    def __init__(self, request, file_obj: File):
        super().__init__(request)
        self.file_obj = file_obj

    def get(self, *args, **kwargs):
        file = File.objects.filter(id=self.file_obj.id).first()
        if not file:
            raise ObjectNotFoundException("File not found")

        if file.upload_status != File.UploadStatus.COMPLETED:
            raise ObjectNotFoundException("File upload is not completed yet")

        url = minio_client.presigned_get_object(
            bucket_name=settings.MINIO_BUCKET,
            object_name=file.minio_path,
            expires=timedelta(hours=1),
        )

        return self.get_response_object(
            obj={
                "url": url,
                "name": file.name,
                "mime_type": file.mime_type,
                "size": file.size,
            },
            status_code=200,
            context={"request": self.request},
        )
