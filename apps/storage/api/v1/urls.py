from django.urls import path

from apps.storage.api.v1 import views

urlpatterns = [
    path("used/", views.UserStorageUsedAPIView.as_view(), name="user-storage-used"),
    path(
        "usage/",
        views.UserStorageUsageAPIView.as_view(),
        name="user-storage-usage",
    ),
    path(
        "subscription/upgrade/",
        views.UpgradePlanAPIView.as_view(),
        name="subscription-upgrade",
    ),
    path(
        "subscription/current/",
        views.CurrentSubscriptionAPIView.as_view(),
        name="subscription-current",
    ),
    path("plan/", views.PlanAPIView.as_view(), name="plan"),
]
