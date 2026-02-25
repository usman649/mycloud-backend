from django.urls import path

from apps.content.api.v1 import views

urlpatterns = [
    path(
        "folder/<int:id>/breadcrumb/",
        views.FolderBreadcrumbAPIView.as_view(),
        name="folder-breadcrumb",
    ),
    path(
        "files/tus-webhook/", views.TusWebhookView.as_view(), name="files-tus-webhook"
    ),
    path(
        "files/<uuid:pk>/download/",
        views.FileDownloadView.as_view(),
        name="files-download",
    ),
    path(
        "folder/",
        views.FolderCreateListAPIView.as_view(),
        name="folder-create-list",
    ),
    path(
        "folder/<int:id>/",
        views.FolderDetailAPIView.as_view(),
        name="folder-detail",
    ),
]
