from drf_yasg.openapi import Response
from rest_framework import status
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from apps.authentication.api.v1.business_logic.user_manager import UserManager
from apps.authentication.api.v1.serializers.user import (
    OTPResendSerializer,
    OTPResponseSerializer,
    OTPSerializer,
    RefreshTokenSerializer,
    RegisterSerializer,
    UserLoginSerializer,
    UserMeSerializer,
    UserPasswordResetSerializer,
    UserSerializer,
    UserUpdateSerializer,
)
from apps.authentication.models import User
from apps.authentication.utils.eskiz import send_sms
from apps.authentication.utils.otp import (
    delete_otp,
    generate_and_store_otp,
    resend_otp,
    send_notification,
    verify_and_delete_otp,
    verify_otp,
)
from apps.core.controllers import BaseController, BaseCRUDController
from apps.core.exceptions import (
    InvalidAuthCredentialsException,
    ObjectNotFoundException,
    PasswordsDontMatchException,
    UserAlreadyExistsException,
)
from apps.storage.api.v1.business_logic.subscription import (
    create_default_free_subscription_for_user,
)
from config import settings

NOTIFICATION_TYPE = settings.NOTIFICATION_TYPE


class UserMeController(BaseCRUDController):
    response_serializer_class = UserMeSerializer

    def get(self, *args, **kwargs) -> Response:
        return self.get_response_object(
            obj=self.request.user,
            status_code=status.HTTP_200_OK,
            context={"request": self.request},
        )


class UserRegisterController(BaseController):
    serializer_class = RegisterSerializer

    def _send_otp(self, user):
        otp_code, otp_key, expires_at = generate_and_store_otp(user.id)
        message = (
            f"Project: MyCloud"
            f"\nuser: {user.id}"
            f"\nphone_number: {user.phone_number}"
            f"\ncode: {otp_code}"
            f"\notp_key: {otp_key}"
            f"\nexpires: {expires_at}"
        )
        if NOTIFICATION_TYPE == "SMS":
            send_sms(user.phone_number, otp_code)
        else:
            send_notification(message)
        return otp_key

    def _execute(self, *args, **kwargs):
        serializer = self.serializer_class(
            data=self.request.data, context={"request": self.request}
        )
        serializer.is_valid(raise_exception=True)

        phone_number = serializer.validated_data.get("phone_number")

        if User.objects.filter(phone_number=phone_number, verified=True).exists():
            raise UserAlreadyExistsException()

        user_none = User.objects.filter(
            phone_number=phone_number, verified=False
        ).first()

        if user_none is None:
            user = serializer.save()
            otp_key = self._send_otp(user)
        else:
            serializer_user = UserSerializer(
                user_none,
                data=serializer.validated_data,
                partial=True,
                context={"request": self.request},
            )
            serializer_user.is_valid(raise_exception=True)
            serializer_user.save()
            otp_key = self._send_otp(user_none)

        return self.get_response_object(
            obj={"result": {"otp_key": otp_key}, "ok": True},
            context={"request": self.request},
            status_code=status.HTTP_201_CREATED,
        )


class OTPVerifyController(BaseController):
    serializer_class = OTPSerializer

    def _execute(self, *args, **kwargs):
        data = self.request.data
        serializer = self.serializer_class(data=data, context={"request": self.request})
        serializer.is_valid(raise_exception=True)

        user_id = verify_and_delete_otp(
            otp_key=serializer.validated_data.get("otp_key"),
            entered_otp=serializer.validated_data.get("otp_code"),
        )

        user = User.objects.filter(id=user_id).first()
        user.verified = True
        user.save(update_fields=["verified"])

        create_default_free_subscription_for_user(user)

        refresh = RefreshToken.for_user(user)
        access_token = str(refresh.access_token)
        refresh_token = str(refresh)

        return self.get_response_object(
            obj={
                "result": {"access_token": access_token, "refresh_token": refresh_token}
            },
            context={"request": self.request},
        )


class OTPResendController(BaseController):
    serializer_class = OTPResendSerializer

    def _execute(self, *args, **kwargs):
        serializer = self.serializer_class(
            data=self.request.data, context={"request": self.request}
        )
        serializer.is_valid(raise_exception=True)

        phone_number = serializer.validated_data.get("phone_number")
        user = User.objects.filter(phone_number=phone_number, verified=False).first()
        if not user:
            raise ObjectNotFoundException(
                message="User with this phone number not found or already verified."
            )

        otp_code, otp_key, expires_at = resend_otp(user.id)

        message = (
            f"Project: MyCloud"
            f"\nuser: {user.id}"
            f"\nphone_number: {user.phone_number}"
            f"\ncode: {otp_code}"
            f"\notp_key: {otp_key}"
            f"\nexpires: {expires_at}"
        )
        if NOTIFICATION_TYPE == "SMS":
            send_sms(user.phone_number, otp_code)
        else:
            send_notification(message)

        return self.get_response_object(
            obj={"result": {"otp_key": otp_key}}, context={"request": self.request}
        )


class UserLoginController(BaseController):
    serializer_class = UserLoginSerializer

    def _execute(self, *args, **kwargs) -> Response:
        serializer = self.serializer_class(
            data=self.request.data, context={"request": self.request}
        )
        serializer.is_valid(raise_exception=True)

        user = serializer.validated_data["user"]
        token = UserManager.get_tokens_for_user(user)

        return self.get_response_object(
            obj={
                "result": token,
            },
            status_code=status.HTTP_200_OK,
            context={"request": self.request},
        )


class RefreshTokenController(BaseController):
    serializer_class = RefreshTokenSerializer

    def _execute(self, *args, **kwargs):
        serializer = self.serializer_class(
            data=self.request.data, context={"request": self.request}
        )
        serializer.is_valid(raise_exception=True)

        refresh_token = serializer.validated_data.get("refresh_token")

        try:
            refresh = RefreshToken(refresh_token)
            refresh.blacklist()

            user_id = refresh.payload.get("user_id")
            user = User.objects.get(id=user_id)

            new_refresh = RefreshToken.for_user(user)
            new_access_token = str(new_refresh.access_token)
            new_refresh_token = str(new_refresh)

            return self.get_response_object(
                obj={
                    "result": {
                        "access_token": new_access_token,
                        "refresh_token": new_refresh_token,
                    },
                },
            )

        except TokenError:
            raise InvalidAuthCredentialsException(
                message="Invalid refresh token."
            ) from None


class UserUpdateController(BaseCRUDController):
    response_serializer_class = UserMeSerializer
    serializer_class = UserUpdateSerializer

    def patch(self, *args, **kwargs):
        serializer = self.serializer_class(
            instance=self.request.user, data=self.request.data, partial=True
        )
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return self.get_response_object(user, context={"request": self.request})


class UserPasswordForgotController(BaseController):
    serializer_class = OTPResendSerializer

    def _execute(self, *args, **kwargs):
        serializer = self.serializer_class(
            data=self.request.data, context={"request": self.request}
        )
        serializer.is_valid(raise_exception=True)

        phone_number = serializer.validated_data.get("phone_number")
        user = User.objects.filter(phone_number=phone_number, verified=True).first()
        if not user:
            raise ObjectNotFoundException(message="User not found")

        otp_code, otp_key, expires_at = resend_otp(user.id)

        message = (
            f"Project: MyCloud"
            f"\nuser: {user.id}"
            f"\nphone_number: {user.phone_number}"
            f"\ncode: {otp_code}"
            f"\notp_key: {otp_key}"
            f"\nexpires: {expires_at}"
        )
        if NOTIFICATION_TYPE == "SMS":
            is_reset = True
            send_sms(user.phone_number, otp_code, is_reset)
        else:
            send_notification(message)

        return self.get_response_object(
            obj={"result": {"otp_key": otp_key}}, context={"request": self.request}
        )


class UserPasswordResetController(BaseController):
    serializer_class = UserPasswordResetSerializer

    def _execute(self, *args, **kwargs):
        serializer = self.serializer_class(
            data=self.request.data, context={"request": self.request}
        )
        serializer.is_valid(raise_exception=True)

        otp_key = serializer.validated_data.get("otp_key")
        password = serializer.validated_data.get("password")
        confirm_password = serializer.validated_data.get("confirm_password")

        if password != confirm_password:
            raise PasswordsDontMatchException("Passwords do not match.")

        user_id = delete_otp(otp_key)

        user = User.objects.filter(id=user_id).first()
        if not user:
            raise ObjectNotFoundException(message="User not found.")

        user.set_password(password)
        user.save(update_fields=["password"])

        return self.get_response_object(context={"request": self.request})


class UserPasswordResendController(BaseController):
    response_serializer_class = OTPResponseSerializer
    serializer_class = OTPResendSerializer

    def _execute(self, *args, **kwargs):
        serializer = self.serializer_class(
            data=self.request.data, context={"request": self.request}
        )
        serializer.is_valid(raise_exception=True)

        phone_number = serializer.validated_data.get("phone_number")
        user = User.objects.filter(phone_number=phone_number, verified=True).first()
        if not user:
            raise ObjectNotFoundException(message="User not found")

        otp_code, otp_key, expires_at = resend_otp(user.id)

        message = (
            f"Project: MyCloud"
            f"\nuser: {user.id}"
            f"\nphone_number: {user.phone_number}"
            f"\ncode: {otp_code}"
            f"\notp_key: {otp_key}"
            f"\nexpires: {expires_at}"
        )
        if NOTIFICATION_TYPE == "SMS":
            is_reset = True
            send_sms(user.phone_number, otp_code, is_reset)
        else:
            send_notification(message)

        return self.get_response_object(
            obj={"otp_key": otp_key}, context={"request": self.request}
        )


class UserPasswordVerifyController(BaseController):
    response_serializer_class = OTPResponseSerializer
    serializer_class = OTPSerializer

    def _execute(self, *args, **kwargs):
        data = self.request.data
        serializer = self.serializer_class(data=data, context={"request": self.request})
        serializer.is_valid(raise_exception=True)

        otp_key = serializer.validated_data.get("otp_key")
        otp_code = serializer.validated_data.get("otp_code")

        verify_otp(
            otp_key=otp_key,
            entered_otp=otp_code,
        )

        return self.get_response_object(
            obj={
                "otp_key": otp_key,
            },
            context={"request": self.request},
        )
