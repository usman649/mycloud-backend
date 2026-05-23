from django.contrib.auth.hashers import make_password
from rest_framework import serializers

from apps.authentication.models import User
from apps.core.exceptions import (
    NewPasswordRequiredException,
    OldPasswordRequiredException,
    PasswordIncorrectException,
    PasswordsDontMatchException,
    ValidationError,
)


class UserMeSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    full_name = serializers.CharField()
    phone_number = serializers.CharField()
    image = serializers.FileField()
    is_blocked = serializers.BooleanField()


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


class UserUpdateSerializer(serializers.ModelSerializer):
    old_password = serializers.CharField(write_only=True, required=False)
    new_password = serializers.CharField(write_only=True, required=False)
    confirm_password = serializers.CharField(write_only=True, required=False)

    class Meta:
        model = User
        fields = (
            "id",
            "image",
            "full_name",
            "old_password",
            "new_password",
            "confirm_password",
        )

    def validate(self, attrs):
        user = self.instance

        old_password = attrs.get("old_password")
        new_password = attrs.get("new_password")
        confirm_password = attrs.get("confirm_password")

        if old_password or new_password or confirm_password:
            if not old_password:
                raise OldPasswordRequiredException("Old password required")

            if not user.check_password(old_password):
                raise PasswordIncorrectException("Incorrect old password")

            if not new_password:
                raise NewPasswordRequiredException("New password required")

            if new_password != confirm_password:
                raise PasswordsDontMatchException("Passwords do not match")

        return attrs

    def update(self, instance, validated_data):
        validated_data.pop("old_password", None)
        new_password = validated_data.pop("new_password", None)
        validated_data.pop("confirm_password", None)

        for attr, value in validated_data.items():
            setattr(instance, attr, value)

        if new_password:
            instance.set_password(new_password)

        instance.save()
        return instance


class UserPasswordResetSerializer(serializers.Serializer):
    otp_key = serializers.CharField()
    password = serializers.CharField()
    confirm_password = serializers.CharField()


class OTPResponseSerializer(serializers.Serializer):
    otp_key = serializers.CharField()
