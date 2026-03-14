from rest_framework import serializers

from apps.authentication.api.v1.serializers.user import UserSerializer
from apps.content.api.v1.serializers.files import FileSerializer
from apps.content.api.v1.serializers.folder import FolderSerializer
from apps.content.models import FileShare, ShareRequest
from apps.core.exceptions import ValidationError


class SharedFileSerializer(serializers.Serializer):
    file = FileSerializer(source="*", read_only=True)
    shared_users = serializers.SerializerMethodField()

    def get_shared_users(self, obj):
        if hasattr(obj, "owner_shares"):
            shares = obj.owner_shares
        else:
            request = self.context.get("request")
            shares = obj.shares.filter(owner=request.user).select_related("shared_with")
        return UserSerializer([s.shared_with for s in shares], many=True).data


class SharedFolderSerializer(serializers.Serializer):
    folder = FolderSerializer(source="*", read_only=True)
    shared_users = serializers.SerializerMethodField()

    def get_shared_users(self, obj):
        if hasattr(obj, "owner_shares"):
            shares = obj.owner_shares
        else:
            request = self.context.get("request")
            shares = obj.shares.filter(owner=request.user).select_related("shared_with")
        return UserSerializer([s.shared_with for s in shares], many=True).data


class FileAccessCheckerSerializer(serializers.Serializer):
    media_id = serializers.UUIDField(required=True)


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
    phone_numbers = serializers.ListField(
        child=serializers.CharField(), required=False, default=[]
    )
    file_ids = serializers.ListField(
        child=serializers.UUIDField(), required=False, default=[]
    )
    folder_ids = serializers.ListField(
        child=serializers.UUIDField(), required=False, default=[]
    )


class FileShareSerializer(serializers.ModelSerializer):
    shared_with = UserSerializer(read_only=True)
    file = FileSerializer(read_only=True)
    folder = FolderSerializer(read_only=True)

    class Meta:
        model = FileShare
        fields = (
            "id",
            "shared_with",
            "file",
            "folder",
            "created_at",
        )


class SharedWithMeUserSerializer(serializers.Serializer):
    owner = UserSerializer(source="*", read_only=True)
    shared_count = serializers.IntegerField()


class SharedByMeUserSerializer(serializers.Serializer):
    shared_with = UserSerializer(source="*", read_only=True)
    shared_count = serializers.IntegerField()


class ShareRequestListSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    requester = UserSerializer(read_only=True)
    owner = UserSerializer(read_only=True)
    status = serializers.CharField()
    message = serializers.CharField()


class ShareRequestCreateSerializer(serializers.Serializer):
    files = serializers.ListField(child=serializers.UUIDField(), required=False)
    folders = serializers.ListField(child=serializers.UUIDField(), required=False)


class ShareRequestUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = ShareRequest
        fields = ("id", "status")
