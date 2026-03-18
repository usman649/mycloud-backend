from rest_framework import serializers

from apps.authentication.api.v1.serializers.user import UserSerializer
from apps.content.api.v1.serializers.files import FileSerializer
from apps.content.api.v1.serializers.folder import FolderSerializer
from apps.content.models import FileShare, ShareRequest, ShareRequestPermission
from apps.core.exceptions import (
    ObjectNotFoundException,
    PermissionAlreadyRequested,
    ValidationError,
)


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
    name = serializers.CharField()
    owner = UserSerializer(read_only=True)
    link = serializers.UUIDField()


class ShareRequestCreateSerializer(serializers.Serializer):
    name = serializers.CharField()
    files = serializers.ListField(child=serializers.UUIDField(), required=False)
    folders = serializers.ListField(child=serializers.UUIDField(), required=False)


class ShareRequestPermissionUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = ShareRequestPermission
        fields = ("id", "status")


class ShareRequestPermissionCreateSerializer(serializers.ModelSerializer):
    link = serializers.UUIDField(write_only=True)

    class Meta:
        model = ShareRequestPermission
        fields = ("link",)

    def validate_link(self, value):
        share_request = ShareRequest.objects.filter(link=value).first()

        if not share_request:
            raise ObjectNotFoundException("Object not found")

        self.context["share_request"] = share_request
        return value

    def validate(self, attrs):
        share_request = self.context.get("share_request")
        requester = self.context.get("request").user

        if ShareRequestPermission.objects.filter(
            request=share_request, requester=requester
        ).exists():
            raise PermissionAlreadyRequested("Permission already requested")

        return attrs

    def create(self, validated_data):
        validated_data.pop("link")
        share_request = self.context.get("share_request")
        return ShareRequestPermission.objects.create(
            request=share_request,
            requester=self.context.get("request").user,
            **validated_data,
        )


class ShareRequestPermissionListSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    request = ShareRequestListSerializer(read_only=True)
    requester = UserSerializer(read_only=True)
    status = serializers.ChoiceField(choices=ShareRequestPermission.Status.choices)


class ShareRequestItemSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    request = ShareRequestListSerializer()
    file = FileSerializer()
    folder = FolderSerializer()


class ShareRequestDetailSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    link = serializers.UUIDField()
    owner = UserSerializer(read_only=True)
    items = ShareRequestItemSerializer(many=True, read_only=True)
    permissions = ShareRequestPermissionListSerializer(many=True, read_only=True)


class ShareRequestCheckPermissionSerializer(serializers.Serializer):
    link = serializers.UUIDField()


class ShareRequestCheckPermissionOwnerSerializer(serializers.Serializer):
    owner = UserSerializer(read_only=True)
