from django.urls import path

from apps.content.api.v1 import views

urlpatterns = [
    path(
        "folder/<uuid:pk>/breadcrumb/",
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
        "folder/<uuid:pk>/",
        views.FolderDetailAPIView.as_view(),
        name="folder-detail",
    ),
    path(
        "favourite-file/",
        views.FavouriteFileCreateListAPIView.as_view(),
        name="favourite-file-create-list",
    ),
    path(
        "favourite-file/<uuid:pk>/",
        views.FavouriteFileDeleteAPIView.as_view(),
        name="favourite-file-delete",
    ),
    path(
        "folder-file/move/",
        views.FolderFileMoveAPIView.as_view(),
        name="folder-file-move",
    ),
    path(
        "folder-file/delete/",
        views.FolderFileDeleteAPIView.as_view(),
        name="folder-file-delete",
    ),
    path(
        "folder-file/rename/",
        views.FolderFileRenameAPIView.as_view(),
        name="folder-file-rename",
    ),
    path(
        "files/<uuid:pk>/preview/",
        views.FilePreviewView.as_view(),
        name="files-preview",
    ),
    path(
        "recent-files/",
        views.RecentFilesAPIView.as_view(),
        name="recent-files",
    ),
]
