from rest_framework import serializers


class FileDownloadSerializer(serializers.Serializer):
    url = serializers.CharField()
    name = serializers.CharField()
    mime_type = serializers.CharField()
    size = serializers.IntegerField()


class FilePreviewSerializer(serializers.Serializer):
    url = serializers.CharField()
    name = serializers.CharField()
    mime_type = serializers.CharField()
    size = serializers.IntegerField()
