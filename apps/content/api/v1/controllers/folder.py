from apps.content.api.v1.serializers.folder import FolderDetailSerializer
from apps.core.controllers.controllers import BaseCRUDController


class FolderBreadcrumbController(BaseCRUDController):
    response_serializer_class = FolderDetailSerializer

    def __init__(self, request, folder_object):
        self.folder_object = folder_object
        self.request = request

    def _execute(self, *args, **kwargs):
        return self.get_response_object(
            self.folder_object, context={"request": self.request}
        )
