from django.urls import include, path

urlpatterns = [
    path(
        "v1/storage/",
        include(
            ("apps.storage.api.v1.urls", "storage"),
            namespace="storage",
        ),
    ),
]
