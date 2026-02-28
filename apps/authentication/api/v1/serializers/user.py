from django.contrib.auth.hashers import make_password
from rest_framework import serializers

from apps.authentication.models import User
from apps.core.exceptions import ValidationError


class UserMeSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    full_name = serializers.CharField()
    phone_number = serializers.CharField()


class RefreshTokenSerializer(serializers.Serializer):
    refresh_token = serializers.CharField()


class OTPResendSerializer(serializers.Serializer):
    phone_number = serializers.CharField()


class TokenSerializer(serializers.Serializer):
    access_token = serializers.CharField()
    refresh_token = serializers.CharField()


class UserLoginSerializer(serializers.Serializer):
    phone_number = serializers.CharField()
    password = serializers.CharField()

    def validate(self, attrs):
        user = User.objects.authenticate(
            phone_number=attrs["phone_number"], password=attrs["password"]
        )
        if not user:
            raise ValidationError(
                message="Invalid phone_number or password",
                message_key="invalid_phone_number_or_password",
            )
        attrs["user"] = user
        return attrs


class OTPSerializer(serializers.Serializer):
    otp_key = serializers.CharField()
    otp_code = serializers.IntegerField()


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = (
            "id",
            "full_name",
            "phone_number",
        )


class RegisterSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "full_name", "phone_number", "password")
        extra_kwargs = {"password": {"write_only": True}}

    def create(self, validated_data):
        validated_data["password"] = make_password(validated_data["password"])
        return super().create(validated_data)


class UserUpdateSerializer(serializers.Serializer):
    image = serializers.FileField(required=False)
    full_name = serializers.CharField(required=False)
    old_password = serializers.CharField(write_only=True, required=False)
    new_password = serializers.CharField(write_only=True, required=False)
    confirm_password = serializers.CharField(write_only=True, required=False)
