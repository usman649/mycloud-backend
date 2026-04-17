from django.urls import path

from apps.payment.api.v1.views.click_card import (
    CardAPIView,
    CardDetailAPIView,
    SetDefaultCardAPIView,
    VerifyCardAPIView,
)
from apps.payment.api.v1.views.subscription import PurchasePlanAPIView

urlpatterns = [
    # Cards
    path(
        "cards/",
        CardAPIView.as_view(),
        name="cards",
    ),
    path(
        "cards/<int:card_id>/",
        CardDetailAPIView.as_view(),
        name="card-detail",
    ),
    path(
        "cards/<int:card_id>/verify/",
        VerifyCardAPIView.as_view(),
        name="card-verify",
    ),
    path(
        "cards/<int:card_id>/set-default/",
        SetDefaultCardAPIView.as_view(),
        name="card-set-default",
    ),
    # Subscription
    path(
        "subscriptions/purchase/",
        PurchasePlanAPIView.as_view(),
        name="subscription-purchase",
    ),
]
