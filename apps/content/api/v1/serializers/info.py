from rest_framework import serializers


class InfoRequestSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    type = serializers.ChoiceField(choices=["file", "folder"])


class SelectionInfoRequestSerializer(serializers.Serializer):
    file_ids = serializers.ListField(
        child=serializers.UUIDField(),
        required=False,
        default=list,
    )
    folder_ids = serializers.ListField(
        child=serializers.UUIDField(),
        required=False,
        default=list,
    )

    def validate(self, attrs):
        file_ids = attrs.get("file_ids", [])
        folder_ids = attrs.get("folder_ids", [])

        if not file_ids and not folder_ids:
            raise serializers.ValidationError(
                "At least one of 'file_ids' or 'folder_ids' is required."
            )

        return attrs


class SelectionInfoSerializer(serializers.Serializer):
    total_size = serializers.IntegerField()
    file_count = serializers.IntegerField()
    folder_count = serializers.IntegerField()