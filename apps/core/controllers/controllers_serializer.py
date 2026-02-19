from rest_framework import serializers


class ControllerDefaultResponseSerializer(serializers.Serializer):
    message = serializers.CharField(default="Ok")
    result = serializers.JSONField(default={})
