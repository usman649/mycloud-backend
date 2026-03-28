from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView

from apps.authentication.api.v1.controllers.auth import (
    OTPResendController,
    OTPVerifyController,
    RefreshTokenController,
    UserLoginController,
    UserMeController,
    UserPasswordForgotController,
    UserPasswordResendController,
    UserPasswordResetController,
    UserPasswordVerifyController,
    UserRegisterController,
    UserUpdateController,
)
from apps.authentication.models import User
from apps.core.core import APIViewObject
from apps.core.swagger import auto_schema


class UserMeView(APIView):
    permission_classes = [IsAuthenticated]

    @auto_schema(
        controller_map={200: UserMeController},
        tags=["User"],
        operation_description="User me information",
    )
    def get(self, request, *args, **kwargs):
        return UserMeController(request=request).execute()


class UserRegisterView(APIView):
    permission_classes = [AllowAny]

    @auto_schema(
        controller_map={201: UserRegisterController},
        tags=["User"],
        operation_description="Register a new user with phone number and full name."
        " An OTP will be sent for verification.",
    )
    def post(self, request, *args, **kwargs):
        return UserRegisterController(request=request).execute()


class OTPVerifyView(APIView):
    permission_classes = [AllowAny]

    @auto_schema(
        controller_map={200: OTPVerifyController},
        tags=["User"],
        operation_description="Verify the OTP sent to the user's phone number."
        " This endpoint should be called after registration to verify"
        " the user's phone number with otp.",
    )
    def post(self, request, *args, **kwargs):
        return OTPVerifyController(request=request).execute()


class UserLoginView(APIView):
    permission_classes = [AllowAny]

    @auto_schema(
        controller_map={200: UserLoginController},
        tags=["User"],
        operation_description="Login a user with phone number.",
    )
    def post(self, request, *args, **kwargs):
        return UserLoginController(request=request).execute()


class OTPResendView(APIView):
    permission_classes = [AllowAny]

    @auto_schema(
        controller_map={200: OTPResendController},
        tags=["User"],
        operation_description="Resend OTP to the user's phone number.",
    )
    def post(self, request, *args, **kwargs):
        return OTPResendController(request=request).execute()


class RefreshTokenView(APIView):
    permission_classes = [AllowAny]

    @auto_schema(
        controller_map={200: RefreshTokenController},
        tags=["User"],
        operation_description="Refresh access and refresh tokens using"
        "a valid refresh token."
        "The old refresh token will be blacklisted and cannot be used again.",
    )
    def post(self, request, *args, **kwargs):
        return RefreshTokenController(request=request).execute()


class UserUpdateAPIView(APIViewObject):
    permission_classes = [IsAuthenticated]
    model = User
    lookup_field = "id"

    @auto_schema(
        controller_map={201: UserUpdateController},
        tags=["User"],
        operation_description="User update",
    )
    def patch(self, request, *args, **kwargs):
        return UserUpdateController(request=request).execute()


class UserPasswordForgotAPIView(APIView):
    permission_classes = [AllowAny]

    @auto_schema(
        controller_map={200: UserPasswordForgotController},
        tags=["User"],
        operation_description="API to resend otp code for restarting password",
    )
    def post(self, request, *args, **kwargs):
        return UserPasswordForgotController(request=request).execute()


class UserPasswordResetAPIView(APIView):
    permission_classes = [AllowAny]

    @auto_schema(
        controller_map={200: UserPasswordResetController},
        tags=["User"],
        operation_description="API to restart password after verifying otp code",
    )
    def patch(self, request, *args, **kwargs):
        return UserPasswordResetController(request=request).execute()


class UserPasswordResendAPIView(APIView):
    permission_classes = [AllowAny]

    @auto_schema(
        controller_map={200: UserPasswordResendController},
        tags=["User"],
        operation_description="Resend OTP to the user's phone number.",
    )
    def post(self, request, *args, **kwargs):
        return UserPasswordResendController(request=request).execute()


class UserPasswordVerifyAPIView(APIView):
    permission_classes = [AllowAny]

    @auto_schema(
        controller_map={200: UserPasswordVerifyController},
        tags=["User"],
        operation_description="Verify the OTP sent to the user's phone number."
        " This endpoint should be called after forgot password to verify"
        " the user's phone number with otp.",
    )
    def post(self, request, *args, **kwargs):
        return UserPasswordVerifyController(request=request).execute()
