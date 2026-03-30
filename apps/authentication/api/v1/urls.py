from django.urls import path

from apps.authentication.api.v1 import views

urlpatterns = [
    path("users/register/", views.UserRegisterView.as_view(), name="users-register"),
    path("users/otp/verify/", views.OTPVerifyView.as_view(), name="users-otp-verify"),
    path("users/login/", views.UserLoginView.as_view(), name="users-login"),
    path("users/otp/resend/", views.OTPResendView.as_view(), name="users-otp-resend"),
    path(
        "users/token-refresh/",
        views.RefreshTokenView.as_view(),
        name="users-token-refresh",
    ),
    path("users/me/", views.UserMeView.as_view(), name="users-me"),
    path("users/<int:id>/", views.UserUpdateAPIView.as_view(), name="users-update"),
    path(
        "users/password/forgot/",
        views.UserPasswordForgotAPIView.as_view(),
        name="user-password-forgot",
    ),
    path(
        "users/password/reset/",
        views.UserPasswordResetAPIView.as_view(),
        name="user-password-reset",
    ),
    path(
        "users/password/resend/",
        views.UserPasswordResendAPIView.as_view(),
        name="user-password-resend",
    ),
    path(
        "users/password/verify/",
        views.UserPasswordVerifyAPIView.as_view(),
        name="user-password-verify",
    ),
]
