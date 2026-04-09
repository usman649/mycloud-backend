from rest_framework import serializers

from apps.storage.models import Plan, PlanItem


class UpgradePlanRequestSerializer(serializers.Serializer):
    plan_id = serializers.IntegerField()


class UpgradePlanResponseSerializer(serializers.Serializer):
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


class CurrentSubscriptionResponseSerializer(serializers.Serializer):
    plan_id = serializers.IntegerField(allow_null=True)
    plan_name = serializers.CharField(allow_null=True)
    billing_period = serializers.CharField(allow_null=True)
    storage_limit = serializers.IntegerField()
    used_storage = serializers.IntegerField()
    available_storage = serializers.IntegerField()


class PlanItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlanItem
        fields = ["id", "feature", "is_available"]


class PlanSerializer(serializers.ModelSerializer):
    items = PlanItemSerializer(many=True, read_only=True)

    class Meta:
        model = Plan
        fields = [
            "id",
            "name",
            "price",
            "billing_period",
            "storage",
            "items",
            "is_popular",
        ]
