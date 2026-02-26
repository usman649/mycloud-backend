from rest_framework import serializers

from apps.authentication.api.v1.serializers.user import UserSerializer
from apps.content.api.v1.serializers.folder import FileSerializer
from apps.content.models import FavouriteFile


class FavouriteFileListSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    user = UserSerializer()
    file = FileSerializer()


class FavouriteFileCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = FavouriteFile
        fields = ["id", "file"]

    def create(self, validated_data):
        user = self.context["request"].user
        file = validated_data["file"]

        obj, created = FavouriteFile.objects.get_or_create(user=user, file=file)

        if not created:
            raise serializers.ValidationError({"detail": "File already in favourites"})

        return obj
