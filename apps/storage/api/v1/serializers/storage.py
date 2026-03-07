from rest_framework import serializers


class UserStorageUsedSerializer(serializers.Serializer):
    storage_limit = serializers.FloatField()
    used_storage = serializers.FloatField()
    percent_used = serializers.FloatField()
    remaining = serializers.FloatField()


class UserStorageUsageSerializer(serializers.Serializer):
    percent_used = serializers.FloatField()
    remaining = serializers.FloatField()
    images = serializers.FloatField()
    videos = serializers.FloatField()
