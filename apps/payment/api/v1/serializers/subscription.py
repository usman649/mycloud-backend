from rest_framework import serializers


class PurchasePlanRequestSerializer(serializers.Serializer):
    plan_id = serializers.IntegerField()
    card_token_id = serializers.IntegerField(required=False, allow_null=True)


class SubscriptionSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    plan_id = serializers.IntegerField()
    status = serializers.CharField()
    auto_renew = serializers.BooleanField()
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField(allow_null=True)


class PurchasePlanResponseSerializer(serializers.Serializer):
    message = serializers.CharField()
    subscription_id = serializers.IntegerField()
    plan_id = serializers.IntegerField()
    plan_name = serializers.CharField()
    billing_period = serializers.CharField()
    storage_limit = serializers.IntegerField()
    used_storage = serializers.IntegerField()
    available_storage = serializers.IntegerField()
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField(allow_null=True)
