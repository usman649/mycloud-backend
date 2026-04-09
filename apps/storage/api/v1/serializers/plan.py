from rest_framework import serializers

from apps.storage.models import Plan, PlanItem


class PlanItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlanItem
        fields = "__all__"


class PlanSerializer(serializers.ModelSerializer):
    features = PlanItemSerializer(many=True, read_only=True, source="items")

    class Meta:
        model = Plan
        fields = "__all__"
