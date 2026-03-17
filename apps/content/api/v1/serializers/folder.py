from rest_framework import serializers

from apps.authentication.api.v1.serializers.user import UserSerializer
from apps.content.api.v1.serializers.files import FileInfoSerializer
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
    owner = UserSerializer(read_only=True)

    class Meta:
        model = Folder
        fields = ("id", "name", "owner", "parent", "created_at")


class FolderFileMoveSerializer(serializers.Serializer):
    target_folder = serializers.UUIDField(required=False, allow_null=True, default=None)
    files = serializers.ListField(
        child=serializers.UUIDField(), required=False, default=[]
    )
    folders = serializers.ListField(
        child=serializers.UUIDField(), required=False, default=[]
    )


class FolderFileDeleteSerializer(serializers.Serializer):
    files = serializers.ListField(
        child=serializers.UUIDField(), required=False, default=[]
    )
    folders = serializers.ListField(
        child=serializers.UUIDField(), required=False, default=[]
    )


class FolderFileRenameSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    type = serializers.CharField()
    name = serializers.CharField()


class FolderInfoSerializer(serializers.Serializer):
    name = serializers.CharField()
    total_size = serializers.IntegerField()
    file_count = serializers.IntegerField()
    folder_count = serializers.IntegerField()
    created_at = serializers.DateTimeField()
