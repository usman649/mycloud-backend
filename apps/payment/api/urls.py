from django.urls import include, path

urlpatterns = [
    path(
        "v1/payment/",
        include(
            ("apps.payment.api.v1.urls", "payment"),
            namespace="payment",
        ),
    ),
]
