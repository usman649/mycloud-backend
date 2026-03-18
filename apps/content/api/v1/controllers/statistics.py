from rest_framework import status
from rest_framework.response import Response

from django.db.models import Count, Sum, Q
from django.db.models.functions import Coalesce

from apps.content.models import File, FileShare
from apps.core.controllers.controllers import BaseController
from apps.storage.models import UserStorage


class StatisticsController(BaseController):

    def _execute(self, *args, **kwargs):
        return self.get(*args, **kwargs)
    
    def get(self, *args, **kwargs):
        user = self.request.user

        file_stats = File.objects.filter(
            owner=user,
            upload_status=File.UploadStatus.COMPLETED,
        ).aggregate(
            image_count=Count("id", filter=Q(mime_type__startswith="image/")),
            image_size=Coalesce(
                Sum("size", filter=Q(mime_type__startswith="image/")), 0
            ),
            video_count=Count("id", filter=Q(mime_type__startswith="video/")),
            video_size=Coalesce(
                Sum("size", filter=Q(mime_type__startswith="video/")), 0
            ),
        )

        shared_with_me_stats = FileShare.objects.filter(
            shared_with=user
        ).aggregate(
            folders=Count("folder_id", distinct=True),
            files=Count("file_id", distinct=True),
            users=Count("owner_id", distinct=True),
        )

        shared_by_me_stats = FileShare.objects.filter(
            owner=user
        ).aggregate(
            folders=Count("folder_id", distinct=True),
            files=Count("file_id", distinct=True),
            users=Count("shared_with_id", distinct=True),
        )

        user_storage = UserStorage.objects.only("storage_limit").filter(user=user).first()
        storage = user_storage.storage_limit if user_storage else 0

        response = {
            "image": {
                "count": file_stats["image_count"],
                "size": file_stats["image_size"],
            },
            "video": {
                "count": file_stats["video_count"],
                "size": file_stats["video_size"],
            },
            "shared_with_me": {
                "folders": shared_with_me_stats["folders"],
                "files": shared_with_me_stats["files"],
                "users": shared_with_me_stats["users"],
            },
            "shared_by_me": {
                "folders": shared_by_me_stats["folders"],
                "files": shared_by_me_stats["files"],
                "users": shared_by_me_stats["users"],
            },
            "storage": storage,
        }

        return Response(response, status=status.HTTP_200_OK)
