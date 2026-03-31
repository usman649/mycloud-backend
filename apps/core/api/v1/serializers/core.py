from rest_framework import serializers

from apps.core.models import Contact, Plan, PlanItem


class ContactSerializer(serializers.ModelSerializer):
    class Meta:
        model = Contact
        fields = [
            "id",
            "email",
            "theme",
            "message",
        ]

class PlanItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlanItem
        fields = [
            "id",
            "feature",
        ]

class PlanSerializer(serializers.ModelSerializer):
    features = PlanItemSerializer(many=True,read_only=True,source="items")
    class Meta:
        model = Plan
        fields = [
            "id",
            "name",
            "price",
            "status",
            "storage",
            "features",
        ]




