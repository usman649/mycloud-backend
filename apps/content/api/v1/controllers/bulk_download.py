from django.conf import settings
from django.http import StreamingHttpResponse
from rest_framework import status
from zipstream import ZIP_DEFLATED, ZipStream

from apps.content.api.v1.serializers.bulk_download import BulkDownloadRequestSerializer
from apps.content.minio_service import minio_client
from apps.content.models import File, Folder
from apps.core.controllers.controllers import BaseCRUDController


class BulkDownloadController(BaseCRUDController):
    serializer_class = BulkDownloadRequestSerializer

    def post(self, *args, **kwargs):
        serializer = self.serializer_class(data=self.request.data)
        serializer.is_valid(raise_exception=True)

        file_ids = serializer.validated_data.get("file_ids", [])
        folder_ids = serializer.validated_data.get("folder_ids", [])

        zs = ZipStream(compress_type=ZIP_DEFLATED, compress_level=1)

        root_files = File.objects.filter(id__in=file_ids, owner=self.request.user)
        for f in root_files:
            self._add_minio_file_to_zip(zs, f, "")

        root_folders = Folder.objects.filter(id__in=folder_ids, owner=self.request.user)
        for folder in root_folders:
            self._add_folder_recursive(zs, folder, folder.name)

        response = StreamingHttpResponse(
            zs, content_type="application/zip", status=status.HTTP_200_OK
        )
        response["Content-Disposition"] = 'attachment; filename="my_cloud_storage.zip"'
        return response

    def _add_minio_file_to_zip(self, zs, file_obj, archive_path_prefix):
        """Helper to pipe a MinIO object into the ZIP stream"""
        zip_internal_path = f"{archive_path_prefix}/{file_obj.name}".strip("/")

        minio_obj = minio_client.get_object(settings.MINIO_BUCKET, file_obj.minio_path)
        # ZipStream adds the file using the MinIO response stream
        zs.add(minio_obj, zip_internal_path)

    def _add_folder_recursive(self, zs, folder_obj, current_path):
        """Recursively walks the database tree to preserve hierarchy"""
        for f in folder_obj.folder_files.all():
            self._add_minio_file_to_zip(zs, f, current_path)

        for child in folder_obj.children.all():
            new_path = f"{current_path}/{child.name}"
            self._add_folder_recursive(zs, child, new_path)
