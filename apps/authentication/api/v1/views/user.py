from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated, AllowAny
from apps.core.swagger import auto_schema

from apps.authentication.api.v1.controllers.auth import UserRegisterController, OTPVerifyController, UserLoginController


class UserRegisterView(APIView):
    permission_classes = [AllowAny]

    @auto_schema(
        controller_map={201: UserRegisterController},
        tags=["User"],
        operation_description="Register a new user with phone number and full name. An OTP will be sent for verification.",
    )
    def post(self, request, *args, **kwargs):
        return UserRegisterController(request=request).execute()


class OTPVerifyView(APIView):
    permission_classes = [AllowAny]

    @auto_schema(
        controller_map={200: OTPVerifyController},
        tags=["User"],
        operation_description="Verify the OTP sent to the user's phone number. This endpoint should be called after registration to verify the user's phone number with otp.",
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