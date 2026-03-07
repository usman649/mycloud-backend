from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.core.swagger import auto_schema
from apps.storage.api.v1.controllers.storage import (
    UserStorageUsageController,
    UserStorageUsedController,
)


class UserStorageUsedAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @auto_schema(
        controller_map={200: UserStorageUsedController},
        tags=["Storage"],
        operation_description="Storage used",
    )
    def get(self, request, *args, **kwargs):
        return UserStorageUsedController(request=request).execute()


class UserStorageUsageAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @auto_schema(
        controller_map={200: UserStorageUsageController},
        tags=["Storage"],
        operation_description="Storage usage",
    )
    def get(self, request, *args, **kwargs):
        return UserStorageUsageController(request=request).execute()
