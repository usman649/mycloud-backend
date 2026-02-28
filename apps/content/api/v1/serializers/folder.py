import uuid

from rest_framework import serializers

from apps.authentication.api.v1.serializers.user import UserSerializer
from apps.content.models import Folder


class FolderBreadcrumbSerializer(serializers.ModelSerializer):
    class Meta:
        model = Folder
        fields = ["id", "name"]


class FolderDetailSerializer(serializers.ModelSerializer):
    breadcrumbs = serializers.SerializerMethodField()

    class Meta:
        model = Folder
        fields = ["id", "name", "parent", "breadcrumbs"]

    def get_breadcrumbs(self, obj):
        folders = obj.get_breadcrumbs()
        return FolderBreadcrumbSerializer(folders, many=True).data


class FolderCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Folder
        fields = ["id", "name", "parent"]


class FolderSerializer(serializers.ModelSerializer):
    owner = UserSerializer()

    class Meta:
        model = Folder
        fields = ("id", "name", "owner", "parent", "created_at")


class FolderFileMoveSerializer(serializers.Serializer):
    target_folder = serializers.IntegerField(required=True)
    files = serializers.ListField(
        child=serializers.UUIDField(), required=False, default=[]
    )
    folders = serializers.ListField(
        child=serializers.IntegerField(), required=False, default=[]
    )


class FolderFileDeleteSerializer(serializers.Serializer):
    files = serializers.ListField(
        child=serializers.UUIDField(), required=False, default=[]
    )
    folders = serializers.ListField(
        child=serializers.IntegerField(), required=False, default=[]
    )


class FlexibleIdField(serializers.Field):
    def to_internal_value(self, data):
        try:
            return uuid.UUID(str(data))
        except (ValueError, AttributeError):
            pass

        try:
            return int(data)
        except (ValueError, TypeError) as err:
            raise serializers.ValidationError("Must be integer or UUID") from err


class FolderFileRenameSerializer(serializers.Serializer):
    id = FlexibleIdField()
    type = serializers.CharField()
    name = serializers.CharField()
