from rest_framework import serializers


class PlanItemSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    feature = serializers.CharField(read_only=True)
    is_available = serializers.BooleanField(read_only=True)


class PlanSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    name = serializers.CharField(read_only=True)
    price = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        read_only=True,
    )
    billing_period = serializers.CharField(read_only=True)
    storage = serializers.IntegerField(read_only=True)
    is_popular = serializers.BooleanField(read_only=True)
    items = PlanItemSerializer(many=True, read_only=True)
