from rest_framework import serializers

from apps.authentication.api.v1.serializers.user import UserSerializer
from apps.content.api.v1.serializers.folder import FolderSerializer
from apps.content.models import PinnedFolder
from apps.core.exceptions import (
    ObjectAlreadyExistsException,
    PinnedFolderLimitException,
)


class PinnedFolderListSerializer(serializers.Serializer):
    folder = FolderSerializer()
    user = UserSerializer()
    created_at = serializers.DateTimeField()


class PinnedFolderCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = PinnedFolder
        fields = ("id", "folder")

    def create(self, validated_data):
        user = self.context["request"].user
        folder = validated_data["folder"]

        if PinnedFolder.objects.filter(user=user).count() >= 5:
            raise PinnedFolderLimitException("You can pin maximum 5 folders")

        obj, created = PinnedFolder.objects.get_or_create(user=user, folder=folder)

        if not created:
            raise ObjectAlreadyExistsException("File already in favourites")

        return obj
