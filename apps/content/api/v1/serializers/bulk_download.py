from rest_framework import serializers


class BulkDownloadRequestSerializer(serializers.Serializer):
    file_ids = serializers.ListField(
        child=serializers.UUIDField(),
        required=False,
        default=[],
        help_text="List of individual file UUIDs to include in the root of the ZIP",
    )
    folder_ids = serializers.ListField(
        child=serializers.UUIDField(),
        required=False,
        default=[],
        help_text="List of folder UUIDs. Contents will be zipped recursively",
    )
