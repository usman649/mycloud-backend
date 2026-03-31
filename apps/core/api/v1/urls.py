from django.urls import path

from apps.core.api.v1 import views

urlpatterns = [
    path(
        "contact/",
        views.ContactAPIView.as_view(),
        name="contact"
    ),
    path(
        'plan/',
        views.PlanAPIView.as_view(),
        name="plan"
    )
]