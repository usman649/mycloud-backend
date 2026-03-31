from django.urls import path

from apps.core.api.v1 import views

urlpatterns = [
    path(
        "contact/",
        views.ContactAPIView.as_view(),
        name="contact"
    ),
    path(
        'price/',
        views.PriceAPIView.as_view(),
        name="price"
    )
]