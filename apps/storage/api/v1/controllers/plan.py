from rest_framework import status

from apps.core.controllers.controllers import BaseCRUDController
from apps.storage.api.v1.serializers.subscription import PlanSerializer
from apps.storage.models import Plan


class PlanController(BaseCRUDController):
    serializer_class = PlanSerializer
    response_serializer_class = PlanSerializer

    def get(self, *args, **kwargs):
        plan = Plan.objects.all()
        return self.get_response(
            plan,
            many=True,
            status_code=status.HTTP_200_OK,
            context={"request": self.request},
        )
