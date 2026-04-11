from django.http import JsonResponse
from django.urls import Resolver404, resolve
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import AuthenticationFailed

from apps.core.exceptions import (
    ActionNotAllowedException,
    BaseUnauthorizedException,
)


class SubscriptionMiddleware:
    PUBLIC_NAMES = [
        "users-login",
        "users-register",
        "users-otp-verify",
        "users-otp-resend",
        "user-password-forgot",
        "user-password-reset",
        "user-password-resend",
        "user-password-verify",
        "plan",
        "contact",
    ]

    BLOCKED_USER_ALLOWED_NAMES = [
        "subscription-upgrade",
        "subscription-current",
        "user-storage-usage",
        "user-storage-used",
    ]

    def __init__(self, get_response):
        self.get_response = get_response

    def get_user_from_jwt(self, request):
        """Manually extract and validate JWT token from request."""
        jwt_auth = JWTAuthentication()
        try:
            result = jwt_auth.authenticate(request)
            if result is None:
                return None
            user, token = result
            return user
        except AuthenticationFailed:
            return None

    def __call__(self, request):
        try:
            url_name = resolve(request.path).url_name
        except Resolver404:
            return JsonResponse({"error": "Not found."}, status=404)

        if url_name in self.PUBLIC_NAMES:
            return self.get_response(request)

        user = self.get_user_from_jwt(request)

        if not user or not user.is_authenticated:
            raise BaseUnauthorizedException()

        if user.is_blocked:
            if url_name in self.BLOCKED_USER_ALLOWED_NAMES:
                return self.get_response(request)

            return ActionNotAllowedException()

        return self.get_response(request)
