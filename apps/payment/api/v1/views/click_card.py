from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from apps.core.swagger import auto_schema
from apps.payment.api.v1.controllers.click_card import (
    AddCardController,
    CardListController,
    DeleteCardController,
    SetDefaultCardController,
    VerifyCardController,
)
from apps.payment.api.v1.serializers.click_card import (
    AddCardRequestSerializer,
    VerifyCardRequestSerializer,
)


class CardAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @auto_schema(
        controller_map={200: CardListController},
        tags=["Payment"],
        operation_description="Get user cards.",
    )
    def get(self, request, *args, **kwargs):
        return CardListController(request=request).execute()

    @auto_schema(
        request_body=AddCardRequestSerializer,
        controller_map={200: AddCardController},
        tags=["Payment"],
        operation_description="Add new card.",
    )
    def post(self, request, *args, **kwargs):
        return AddCardController(request=request).execute()


class CardDetailAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @auto_schema(
        controller_map={200: DeleteCardController},
        tags=["Payment"],
        operation_description="Delete card.",
    )
    def delete(self, request, card_id, *args, **kwargs):
        return DeleteCardController(request=request).execute(card_token_id=card_id)


class VerifyCardAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @auto_schema(
        request_body=VerifyCardRequestSerializer,
        controller_map={200: VerifyCardController},
        tags=["Payment"],
        operation_description="Verify card with SMS code.",
    )
    def post(self, request, card_id, *args, **kwargs):
        return VerifyCardController(request=request).execute(card_token_id=card_id)


class SetDefaultCardAPIView(APIView):
    permission_classes = [IsAuthenticated]

    @auto_schema(
        controller_map={200: SetDefaultCardController},
        tags=["Payment"],
        operation_description="Set card as default.",
    )
    def post(self, request, card_id, *args, **kwargs):
        return SetDefaultCardController(request=request).execute(card_token_id=card_id)
