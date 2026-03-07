from django.db.models import Sum
from django.db.models.functions import Coalesce

from apps.content.models import File
from apps.core.controllers.controllers import BaseController
from apps.core.exceptions import ObjectNotFoundException
from apps.storage.api.v1.serializers.storage import (
    UserStorageUsageSerializer,
    UserStorageUsedSerializer,
)
from apps.storage.models import UserStorage


class UserStorageUsedController(BaseController):
    response_serializer_class = UserStorageUsedSerializer

    def _execute(self, *args, **kwargs):
        user = self.request.user
        storage = UserStorage.objects.filter(user=user).first()
        if not storage:
            raise ObjectNotFoundException("Storage not found")

        percent_used = 0
        if storage.storage_limit > 0:
            percent_used = (storage.used_storage / storage.storage_limit) * 100

        return self.get_response_object(
            obj={
                "storage_limit": storage.storage_limit,
                "used_storage": storage.used_storage,
                "percent_used": percent_used,
                "remaining": storage.storage_limit - storage.used_storage,
            },
            status_code=200,
            context={"request": self.request},
        )


class UserStorageUsageController(BaseController):
    response_serializer_class = UserStorageUsageSerializer

    def _execute(self, *args, **kwargs):
        user = self.request.user
        storage = UserStorage.objects.filter(user=user).first()
        if not storage:
            raise ObjectNotFoundException("Storage not found")

        images_bytes = (
            File.objects.filter(
                owner=user,
                upload_status=File.UploadStatus.COMPLETED,
                mime_type__startswith="image",
            ).aggregate(total=Coalesce(Sum("size"), 0))["total"]
            or 0
        )

        videos_bytes = (
            File.objects.filter(
                owner=user,
                upload_status=File.UploadStatus.COMPLETED,
                mime_type__startswith="video",
            ).aggregate(total=Coalesce(Sum("size"), 0))["total"]
            or 0
        )

        obj = {
            "percent_used": storage.used_storage / storage.storage_limit * 100,
            "remaining": storage.storage_limit - storage.used_storage,
            "images": images_bytes,
            "videos": videos_bytes,
        }

        return self.get_response_object(
            obj=obj,
            status_code=200,
            context={"request": self.request},
        )
