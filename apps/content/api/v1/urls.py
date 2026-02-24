from django.urls import path

from apps.content.api.v1 import views

urlpatterns = [
    path(
        "folder/<int:id>/breadcrumb/",
        views.FolderBreadcrumbAPIView.as_view(),
        name="folder-breadcrumb",
    ),
]
