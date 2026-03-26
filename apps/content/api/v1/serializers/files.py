from datetime import timedelta

from django.conf import settings
from rest_framework import serializers

from apps.authentication.api.v1.serializers.user import UserSerializer
from apps.content.minio_service import minio_client
from apps.content.models import File


class FileSerializer(serializers.ModelSerializer):
    owner = UserSerializer(read_only=True)
    is_favourite = serializers.BooleanField(read_only=True)
    thumbnail_path = serializers.SerializerMethodField()

    class Meta:
        model = File
        fields = (
            "id",
            "name",
            "owner",
            "size",
            "mime_type",
            "minio_path",
            "upload_status",
            "created_at",
            "captured_at",
            "is_favourite",
            "thumbnail_path",
            "preview_status",
            "preview_type",
            "preview_meta",
        )

    def get_thumbnail_path(self, obj):
        if not obj.thumbnail_path:
            return None

        return minio_client.presigned_get_object(
            bucket_name=settings.MINIO_BUCKET,
            object_name=obj.thumbnail_path,
            expires=timedelta(hours=1),
        )


class FileDownloadSerializer(serializers.Serializer):
    url = serializers.CharField()
    name = serializers.CharField()
    mime_type = serializers.CharField()
    size = serializers.IntegerField()
    captured_at = serializers.DateTimeField()


class FilePreviewSerializer(serializers.Serializer):
    url = serializers.CharField(allow_null=True)
    name = serializers.CharField()
    mime_type = serializers.CharField()
    size = serializers.IntegerField()
    captured_at = serializers.DateTimeField()
    preview_status = serializers.CharField()
    preview_type = serializers.CharField(allow_blank=True)
    preview_meta = serializers.JSONField(default=dict)


class FileInfoSerializer(serializers.Serializer):
    name = serializers.CharField()
    size = serializers.IntegerField()
    created_at = serializers.DateTimeField()
    captured_at = serializers.DateTimeField()


class FileItemSerializer(serializers.Serializer):
    name = serializers.CharField()
    size = serializers.IntegerField()
    type = serializers.CharField()
    uuid = serializers.UUIDField()


class FilesCheckDuplicateSerializer(serializers.Serializer):
    files = FileItemSerializer(many=True)


class FilesCheckDuplicateResponseSerializer(serializers.Serializer):
    uuid = serializers.UUIDField()
    is_duplicate = serializers.BooleanField()
