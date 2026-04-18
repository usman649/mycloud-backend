from rest_framework import serializers


class AddCardRequestSerializer(serializers.Serializer):
    card_number = serializers.CharField(max_length=16)
    expire_date = serializers.CharField(max_length=4)

    def validate_expire_date(self, value):
        if len(value) != 4 or not value.isdigit():
            raise serializers.ValidationError("Expire date must be in MMYY format.")
        return value

    def validate_card_number(self, value):
        if len(value) != 16 or not value.isdigit():
            raise serializers.ValidationError("Card number must be 16 numbers.")
        return value


class VerifyCardRequestSerializer(serializers.Serializer):
    sms_code = serializers.CharField(max_length=10)


class CardResponseSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    masked_card_number = serializers.CharField()
    phone_number = serializers.CharField()
    status = serializers.CharField()
    is_default = serializers.BooleanField()
    verified_at = serializers.DateTimeField(allow_null=True)


class CardTokenSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    masked_card_number = serializers.CharField()
    is_default = serializers.BooleanField()
    status = serializers.CharField()
