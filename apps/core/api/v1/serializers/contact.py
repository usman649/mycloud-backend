from rest_framework import serializers
from apps.core.models import (
    Price,
    PriceDescription,
    Contact,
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

class PriceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Price
        fields = [
            'id',
            'number',
            'name',
            'status',
        ]

class PriceDescriptionSerializer(serializers.ModelSerializer):
    price = PriceSerializer(read_only=True)
    name = serializers.SerializerMethodField()
    class Meta:
        model = PriceDescription
        fields = [
            'price',
            'name',
        ]
    def get_name(self, obj):
        return [obj.name]
