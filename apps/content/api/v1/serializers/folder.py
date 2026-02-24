from rest_framework import serializers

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
