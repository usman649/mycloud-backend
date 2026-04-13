from django.http import JsonResponse
from django.urls import Resolver404, resolve
from rest_framework import status
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import AuthenticationFailed


class SubscriptionMiddleware:
    SKIP_PREFIXES = ["/admin/", "/static/", "/media/"]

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
        "schema-json",
        "schema-swagger-ui",
        "schema-redoc",
    ]

    BLOCKED_USER_ALLOWED_NAMES = [
        "subscription-upgrade",
        "subscription-current",
        "user-storage-usage",
        "user-storage-used",
        "users-me",
    ]

    def __init__(self, get_response):
        self.get_response = get_response

    def get_user_from_jwt(self, request):
        jwt_auth = JWTAuthentication()
        try:
            result = jwt_auth.authenticate(request)
            if result is None:
                return None
            user, _token = result
            return user
        except AuthenticationFailed:
            return None

    def __call__(self, request):
        if any(request.path_info.startswith(prefix) for prefix in self.SKIP_PREFIXES):
            return self.get_response(request)

        try:
            match = resolve(request.path_info)
            url_name = match.url_name
        except Resolver404:
            return JsonResponse(
                {"message": "Not found.", "message_key": "not_found"},
                status=status.HTTP_404_NOT_FOUND,
            )

        if url_name in self.PUBLIC_NAMES:
            return self.get_response(request)

        user = self.get_user_from_jwt(request)

        if not user or not user.is_authenticated:
            return JsonResponse(
                {
                    "message": "Authentication credentials are invalid.",
                    "message_key": "unauthorized",
                },
                status=status.HTTP_401_UNAUTHORIZED,
            )

        request.user = user

        if user.is_blocked and url_name not in self.BLOCKED_USER_ALLOWED_NAMES:
            return JsonResponse(
                {
                    "message": "Action not allowed.",
                    "message_key": "action_not_allowed",
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        return self.get_response(request)
