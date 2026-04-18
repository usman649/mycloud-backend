from apps.core.controllers.controllers import BaseController
from apps.core.exceptions import ObjectAlreadyExistsException, PaymentException
from apps.payment.api.v1.business_logic.click_card import (
    add_card,
    delete_card,
    set_default_card,
    verify_card,
)
from apps.payment.api.v1.serializers.click_card import (
    AddCardRequestSerializer,
    CardTokenSerializer,
    VerifyCardRequestSerializer,
)
from apps.payment.models import UserCardToken


class BaseCardController(BaseController):
    response_serializer_class = CardTokenSerializer

    def _get_user_card_token(self, *, card_token_id):
        card_token = UserCardToken.objects.filter(
            id=card_token_id,
            user=self.request.user,
        ).first()

        if card_token:
            return card_token

        raise PaymentException(
            message="Card not found.",
            message_key="card_not_found",
        )


class AddCardController(BaseCardController):
    def _execute(self, *args, **kwargs):
        serializer = AddCardRequestSerializer(data=self.request.data)
        serializer.is_valid(raise_exception=True)

        card_number = serializer.validated_data.get("card_number")
        expire_date = serializer.validated_data.get("expire_date")

        masked_card = card_number[:6] + "******" + card_number[12:]

        already_added = UserCardToken.objects.filter(
            user=self.request.user,
            status=UserCardToken.Status.VERIFIED,
            masked_card_number=masked_card,
        ).first()

        if already_added:
            raise ObjectAlreadyExistsException(
                message="This card already exist.",
                message_key="card_already_exist",
            )

        card_token = add_card(
            user=self.request.user,
            card_number=card_number,
            expire_date=expire_date,
        )

        return self.get_response(
            obj=card_token,
            context={"request": self.request},
        )


class VerifyCardController(BaseCardController):
    def _execute(self, *args, **kwargs):
        serializer = VerifyCardRequestSerializer(data=self.request.data)
        serializer.is_valid(raise_exception=True)

        card_token = self._get_user_card_token(
            card_token_id=kwargs.get("card_token_id", 0)
        )

        card_token = verify_card(
            card_token=card_token,
            sms_code=serializer.validated_data["sms_code"],
        )

        return self.get_response(
            obj=card_token,
            context={"request": self.request},
        )


class DeleteCardController(BaseCardController):
    def _execute(self, *args, **kwargs):
        card_token = self._get_user_card_token(
            card_token_id=kwargs.get("card_token_id", 0)
        )

        card_token = delete_card(
            user=self.request.user,
            card_token=card_token,
        )

        return self.get_response(
            obj=card_token,
            context={"request": self.request},
        )


class SetDefaultCardController(BaseCardController):
    def _execute(self, *args, **kwargs):
        card_token = self._get_user_card_token(
            card_token_id=kwargs.get("card_token_id", 0)
        )

        card_token = set_default_card(
            user=self.request.user,
            card_token=card_token,
        )

        return self.get_response(
            obj=card_token,
            context={"request": self.request},
        )


class CardListController(BaseCardController):
    def _execute(self, *args, **kwargs):
        cards = UserCardToken.objects.filter(
            user=self.request.user, status=UserCardToken.Status.VERIFIED
        ).order_by("-is_default", "-created_at")

        return self.get_response(
            obj=cards,
            many=True,
            context={"request": self.request},
        )
