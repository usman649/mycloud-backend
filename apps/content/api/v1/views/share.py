from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.content.api.v1.controllers.share import (
    FileShareController,
    SharedByMeController,
    SharedByMeFoldersController,
    SharedByMeUserFilesController,
    SharedUserFilesController,
    SharedWithMeController,
)
from apps.core.swagger import auto_schema


class FileShareAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @auto_schema(
        controller_map={201: FileShareController},
        tags=["Share"],
        operation_description="Share files/folders with a user by phone number",
    )
    def post(self, request, *args, **kwargs):
        return FileShareController(request=request).execute()

    @auto_schema(
        controller_map={200: FileShareController},
        tags=["Share"],
        operation_description="List all shares you've granted",
    )
    def get(self, request, *args, **kwargs):
        return FileShareController(request=request).execute()

    @auto_schema(
        controller_map={200: FileShareController},
        tags=["Share"],
        operation_description="Revoke specific file/folder shares",
    )
    def delete(self, request, *args, **kwargs):
        return FileShareController(request=request).execute()


class FileSharedByMeUserAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @auto_schema(
        controller_map={200: SharedByMeUserFilesController},
        tags=["Share"],
        operation_description="View files/folders shared by me to specific user",
    )
    def get(self, request, user_id, folder_id=None, *args, **kwargs):
        return SharedByMeUserFilesController(
            request=request, user_id=user_id, folder_id=folder_id
        ).execute()


class SharedWithMeAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @auto_schema(
        controller_map={200: SharedWithMeController},
        tags=["Share"],
        operation_description="List users who shared files with me",
    )
    def get(self, request, *args, **kwargs):
        return SharedWithMeController(request=request).execute()


class SharedByMeAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @auto_schema(
        controller_map={200: SharedByMeController},
        tags=["Share"],
        operation_description="List users to whom i share file",
    )
    def get(self, request, *args, **kwargs):
        return SharedByMeController(request=request).execute()


class SharedByMeFoldersAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @auto_schema(
        controller_map={200: SharedByMeFoldersController},
        tags=["Share"],
        operation_description="Shared by me folders",
    )
    def get(self, request, folder_id, *args, **kwargs):
        return SharedByMeFoldersController(
            request=request, folder_id=folder_id
        ).execute()


class SharedUserFilesAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @auto_schema(
        controller_map={200: SharedUserFilesController},
        tags=["Share"],
        operation_description="View files/folders shared by a specific user",
    )
    def get(self, request, user_id, folder_id=None, *args, **kwargs):
        return SharedUserFilesController(
            request=request, user_id=user_id, folder_id=folder_id
        ).execute()
