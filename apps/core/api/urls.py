from django.urls import include, path

urlpatterns = [
    path(
        "v1/base/",
        include(
            ("apps.core.api.v1.urls", "base"),
            namespace="base",
        ),
    ),
]
