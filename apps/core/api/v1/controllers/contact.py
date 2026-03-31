from apps.core.models import (
    Plan,
    Contact,
    PlanItem
)
from apps.core.api.v1.serializers.contact import (
    ContactSerializer,
    PlanSerializer,
    PlanItemSerializer
)
from apps.core.controllers import BaseCRUDController
from rest_framework import status

class ContactController(BaseCRUDController):
    serializer_class = ContactSerializer
    response_serializer_class = ContactSerializer

    def post(self,*args,**kwargs):
        serializer = self.serializer_class(
            data=self.request.data,context={'request': self.request}
        )

        serializer.is_valid(raise_exception=True)
        contact = serializer.save()
        return self.get_response_object(
            contact,
            status_code=status.HTTP_201_CREATED,
            context={'request': self.request}
        )


class PlanController(BaseCRUDController):
    serializer_class = PlanItemSerializer
    response_serializer_class = PlanItemSerializer

    def get(self,*args,**kwargs):
        plan = PlanItem.objects.all()
        return self.get_response(
            plan,
            many=True,
            status_code=status.HTTP_200_OK,
            context={'request': self.request}
        )
