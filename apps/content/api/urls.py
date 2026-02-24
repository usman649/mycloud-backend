from django.urls import include, path

urlpatterns = [
    path(
        "v1/folder/",
        include(
            ("apps.content.api.v1.urls", "content"),
            namespace="content",
        ),
    ),
]
