from apps.core.controllers.controllers import BaseController
from apps.storage.api.v1.business_logic.subscription import (
    get_current_user_subscription_info,
)
from apps.storage.api.v1.serializers.subscription import (
    CurrentSubscriptionResponseSerializer,
)


class CurrentSubscriptionController(BaseController):
    response_serializer_class = CurrentSubscriptionResponseSerializer

    def _execute(self, *args, **kwargs):
        data = get_current_user_subscription_info(self.request.user)
        return self.get_response_object(data)
