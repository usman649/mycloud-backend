import hashlib
from datetime import timedelta

from django.conf import settings
from rest_framework_simplejwt.tokens import AccessToken

from apps.authentication.models import User
from apps.content.api.v1.serializers.files import (
    FileDownloadSerializer,
    FilePreviewSerializer,
    FilesCheckDuplicateResponseSerializer,
    FilesCheckDuplicateSerializer,
    FileSerializer,
)
from apps.content.api.v1.tasks import (
    process_image_pipeline,
    process_video_pipeline,
)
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

        if not minio_path:
            File.objects.filter(tus_id=tus_id).update(
                upload_status=File.UploadStatus.FAILED,
            )
            return self.get_response_object(
                obj={"message": "Upload completed but storage key is missing."},
                status_code=400,
                context={"request": self.request},
            )

        File.objects.filter(tus_id=tus_id).update(
            upload_status=File.UploadStatus.COMPLETED,
            minio_path=minio_path,
        )
        file = File.objects.filter(tus_id=tus_id).first()

        if not file:
            return ObjectNotFoundException("File not found")

        storage_obj = file.owner.storage
        storage_obj.used_storage += file.size
        storage_obj.save()

        mime_type = file.mime_type or ""

        if mime_type.startswith("video/"):
            File.objects.filter(id=file.id).update(
                preview_status=File.PreviewStatus.PENDING,
                preview_path="",
                preview_mime_type="",
                preview_type="",
                preview_meta={},
            )
            queue_name = "light" if file.size < 52428800 else "heavy"
            process_video_pipeline.apply_async(args=[str(file.id)], queue=queue_name)

        elif mime_type.startswith("image/"):
            File.objects.filter(id=file.id).update(
                preview_status=File.PreviewStatus.PENDING,
                preview_path="",
                preview_mime_type="",
                preview_type="",
                preview_meta={},
            )
            process_image_pipeline.delay(str(file.id))

        else:
            File.objects.filter(id=file.id).update(
                preview_status=File.PreviewStatus.NOT_REQUIRED,
                preview_path="",
                preview_mime_type="",
                preview_type="",
                preview_meta={},
            )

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

        if upload.get("IsPartial"):
            return self.get_response_object(
                obj={"message": "Partial chunks ignored."},
                status_code=200,
                context={"request": self.request},
            )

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
                "captured_at": file.captured_at,
            },
            status_code=200,
            context={"request": self.request},
        )


class RecentFilesController(BaseController):
    response_serializer_class = FileSerializer

    def _execute(self, *args, **kwargs):
        size = int(self.request.query_params.get("size", 5))
        files = File.objects.filter(
            owner=self.request.user, upload_status=File.UploadStatus.COMPLETED
        ).order_by("-created_at")[:size]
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

        mime_type = file.mime_type or ""

        if not (mime_type.startswith("image/") or mime_type.startswith("video/")):
            raise ObjectNotFoundException("Preview is not supported for this file")

        if file.preview_status in [
            File.PreviewStatus.PENDING,
            File.PreviewStatus.PROCESSING,
        ]:
            fallback_url = None
            if file.minio_path:
                fallback_url = minio_client.presigned_get_object(
                    bucket_name=settings.MINIO_BUCKET,
                    object_name=file.minio_path,
                    expires=timedelta(hours=1),
                )

            return self.get_response_object(
                obj={
                    "url": fallback_url,
                    "streams": [],
                    "name": file.name,
                    "mime_type": file.preview_mime_type or mime_type,
                    "size": file.size,
                    "captured_at": file.captured_at,
                    "preview_status": file.preview_status,
                    "preview_type": file.preview_type,
                    "preview_meta": file.preview_meta,
                },
                status_code=202,
                context={"request": self.request},
            )

        if file.preview_status != File.PreviewStatus.COMPLETED or not file.preview_path:
            return self.get_response_object(
                obj={
                    "url": None,
                    "streams": [],
                    "name": file.name,
                    "mime_type": file.preview_mime_type or mime_type,
                    "size": file.size,
                    "captured_at": file.captured_at,
                    "preview_status": file.preview_status,
                    "preview_type": file.preview_type,
                    "preview_meta": file.preview_meta,
                },
                status_code=422,
                context={"request": self.request},
            )

        url = minio_client.presigned_get_object(
            bucket_name=settings.MINIO_BUCKET,
            object_name=file.preview_path,
            expires=timedelta(hours=1),
        )

        streams = []
        if file.preview_meta and "streams" in file.preview_meta:
            for stream in file.preview_meta["streams"]:
                s_url = minio_client.presigned_get_object(
                    bucket_name=settings.MINIO_BUCKET,
                    object_name=stream["path"],
                    expires=timedelta(hours=1),
                )
                streams.append(
                    {
                        "label": stream.get("label", ""),
                        "url": s_url,
                        "height": stream.get("height", 0),
                    }
                )

        return self.get_response_object(
            obj={
                "url": url,
                "streams": streams,
                "name": file.name,
                "mime_type": file.preview_mime_type or mime_type,
                "size": file.size,
                "captured_at": file.captured_at,
                "preview_status": file.preview_status,
                "preview_type": file.preview_type,
                "preview_meta": file.preview_meta,
            },
            status_code=200,
            context={"request": self.request},
        )


class GalleryController(BaseController):
    response_serializer_class = FileSerializer

    def _execute(self, *args, **kwargs):
        files = File.objects.filter(
            owner=self.request.user, upload_status=File.UploadStatus.COMPLETED
        ).order_by("-captured_at")
        return self.get_paginated_response(files, context={"request": self.request})


class FilesCheckDuplicateController(BaseController):
    response_serializer_class = FilesCheckDuplicateResponseSerializer
    serializer_class = FilesCheckDuplicateSerializer

    def _execute(self, *args, **kwargs):
        serializer = self.serializer_class(data=self.request.data)
        serializer.is_valid(raise_exception=True)
        files_data = serializer.validated_data.get("files")

        hashes = [
            hashlib.sha256(
                f"{file_data['name']}:{file_data['size']}:{file_data['type']}".encode()
            ).hexdigest()
            for file_data in files_data
        ]

        existing_hashes = set(
            File.objects.filter(
                owner=self.request.user,
                file_hash__in=hashes,
                upload_status=File.UploadStatus.COMPLETED,
            ).values_list("file_hash", flat=True)
        )

        results = [
            {
                "uuid": file_data.get("uuid"),
                "is_duplicate": hash in existing_hashes,
            }
            for file_data, hash in zip(files_data, hashes, strict=False)
        ]

        return self.get_response(results, many=True, context={"request": self.request})
