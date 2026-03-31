from rest_framework import serializers
from apps.core.models import (
    Contact,
    Plan,
    PlanItem
)

class ContactSerializer(serializers.ModelSerializer):
    class Meta:
        model = Contact
        fields = [
            'id',
            'email',
            'theme',
            'message',
        ]

class PlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = Plan
        fields = [
            'id',
            'name',
            'price',
            'status',
        ]

class PlanItemSerializer(serializers.ModelSerializer):
    plan = PlanSerializer(read_only=True)
    name = serializers.SerializerMethodField()
    class Meta:
        model = PlanItem
        fields = [
            'plan',
            'name',
        ]
    def get_name(self, obj):
        return [obj.name]
