from rest_framework import status

from apps.content.api.v1.serializers.pinned_folders import (
    PinnedFolderCreateSerializer,
    PinnedFolderListSerializer,
)
from apps.content.models import PinnedFolder
from apps.core.controllers.controllers import BaseController, BaseCRUDController
from apps.core.exceptions import ObjectNotFoundException


class PinnedFoldersCreateListController(BaseCRUDController):
    response_serializer_class = PinnedFolderListSerializer
    serializer_class = PinnedFolderCreateSerializer

    def get(self, *args, **kwargs):
        pinned_folders = PinnedFolder.objects.filter(user=self.request.user)
        return self.get_response(
            pinned_folders, many=True, context={"request": self.request}
        )

    def post(self, *args, **kwargs):
        serializer = self.serializer_class(
            data=self.request.data, context={"request": self.request}
        )
        serializer.is_valid(raise_exception=True)
        pinned_folder = serializer.save(user=self.request.user)

        return self.get_response_object(
            pinned_folder,
            status_code=status.HTTP_201_CREATED,
            context={"request": self.request},
        )


class PinnedFoldersDeleteController(BaseController):
    def __init__(self, request, folder_id):
        super().__init__(request)
        self.folder_id = folder_id

    def _execute(self, *args, **kwargs):
        pinned_folder = PinnedFolder.objects.filter(
            user_id=self.request.user.id, folder_id=self.folder_id
        ).first()

        if not pinned_folder:
            raise ObjectNotFoundException("Object not found")

        pinned_folder.delete()

        return self.get_response_object(
            context={"request": self.request}, status_code=status.HTTP_204_NO_CONTENT
        )
