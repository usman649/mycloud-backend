from rest_framework import serializers

from apps.authentication.api.v1.serializers.user import UserSerializer
from apps.content.models import File


class FileSerializer(serializers.ModelSerializer):
    owner = UserSerializer(read_only=True)
    is_favourite = serializers.BooleanField(read_only=True)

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
            "is_favourite",
        )


class FileDownloadSerializer(serializers.Serializer):
    url = serializers.CharField()
    name = serializers.CharField()
    mime_type = serializers.CharField()
    size = serializers.IntegerField()


class FilePreviewSerializer(serializers.Serializer):
    url = serializers.CharField()
    name = serializers.CharField()
    mime_type = serializers.CharField()
    size = serializers.IntegerField()
