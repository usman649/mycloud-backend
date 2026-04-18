from rest_framework import serializers


class CurrentSubscriptionResponseSerializer(serializers.Serializer):
    plan_id = serializers.IntegerField(allow_null=True)
    plan_name = serializers.CharField(allow_null=True)
    billing_period = serializers.CharField(allow_null=True)
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField()
    storage_limit = serializers.IntegerField()
    used_storage = serializers.IntegerField()
    available_storage = serializers.IntegerField()
