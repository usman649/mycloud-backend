from django.urls import include, path

urlpatterns = [
    path(
        "v1/content/",
        include(
            ("apps.content.api.v1.urls", "content"),
            namespace="content",
        ),
    ),
]
