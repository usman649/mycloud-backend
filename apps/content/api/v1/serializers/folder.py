from rest_framework import serializers

from apps.authentication.api.v1.serializers.user import UserSerializer
from apps.content.models import File, Folder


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
        fields = ["id", "name", "owner", "parent"]


class FolderSerializer(serializers.ModelSerializer):
    owner = UserSerializer()

    class Meta:
        model = Folder
        fields = ("id", "name", "owner", "parent")


class FileSerializer(serializers.ModelSerializer):
    owner = UserSerializer()

    class Meta:
        model = File
        fields = (
            "id",
            "name",
            "owner",
            "size",
            "mime_type",
            "upload_status",
            "created_at",
        )
