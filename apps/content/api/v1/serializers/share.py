from rest_framework import serializers

from apps.authentication.api.v1.serializers.user import UserSerializer
from apps.content.models import FileShare
from apps.core.exceptions import ValidationError


class FileShareCreateSerializer(serializers.Serializer):
    phone_numbers = serializers.ListField(child=serializers.CharField())
    file_ids = serializers.ListField(
        child=serializers.UUIDField(), required=False, default=[]
    )
    folder_ids = serializers.ListField(
        child=serializers.UUIDField(), required=False, default=[]
    )

    def validate(self, attrs):
        if not attrs.get("file_ids") and not attrs.get("folder_ids"):
            raise ValidationError(
                message="At least one file_id or folder_id is required",
                message_key="file_or_folder_required",
            )
        return attrs


class FileShareDeleteSerializer(serializers.Serializer):
    phone_numbers = serializers.ListField(child=serializers.CharField())
    file_ids = serializers.ListField(
        child=serializers.UUIDField(), required=False, default=[]
    )
    folder_ids = serializers.ListField(
        child=serializers.UUIDField(), required=False, default=[]
    )

    def validate(self, attrs):
        if not attrs.get("file_ids") and not attrs.get("folder_ids"):
            raise ValidationError(
                message="At least one file_id or folder_id is required",
                message_key="file_or_folder_required",
            )
        return attrs


class FileShareSerializer(serializers.ModelSerializer):
    shared_with = UserSerializer()
    file_name = serializers.CharField(source="file.name", default=None)
    folder_name = serializers.CharField(source="folder.name", default=None)

    class Meta:
        model = FileShare
        fields = (
            "id",
            "shared_with",
            "file",
            "file_name",
            "folder",
            "folder_name",
            "created_at",
        )


class SharedWithMeUserSerializer(serializers.Serializer):
    owner = UserSerializer(read_only=True)
    shared_count = serializers.IntegerField()
