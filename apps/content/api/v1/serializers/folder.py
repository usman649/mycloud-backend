from rest_framework import serializers

from apps.authentication.api.v1.serializers.user import UserSerializer
from apps.content.models import Folder
from apps.core.exceptions import ValidationError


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
        fields = ["id", "name", "parent", "is_sync"]


class FolderSerializer(serializers.ModelSerializer):
    owner = UserSerializer(read_only=True)

    class Meta:
        model = Folder
        fields = ("id", "name", "owner", "parent", "is_sync", "created_at")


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


class FolderListFilterSerializer(serializers.Serializer):
    search = serializers.CharField(required=False, allow_blank=True)
    type = serializers.ChoiceField(
        choices=["all", "image", "video"],
        required=False,
        default="all",
    )
    start_date = serializers.DateField(required=False)
    end_date = serializers.DateField(required=False)

    def validate(self, attrs):
        start_date = attrs.get("start_date")
        end_date = attrs.get("end_date")

        if start_date and end_date and start_date > end_date:
            raise ValidationError(
                message="end_date must be greater than or equal to start_date",
            )

        return attrs
