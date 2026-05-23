import hashlib
import time

import requests
from django.conf import settings

from apps.core.exceptions import ClickAPIException, PaymentException

PAYMENT_ERROR_CODES = {
    -1000: {
        "message_key": "click_payment_failed",
        "message": "Payment failed.",
    },
    -5033: {
        "message_key": "sender_recipient_same",
        "message": "Recipient details must not match sender details.",
    },
    -5032: {
        "message_key": "transfer_limit_exceeded",
        "message": "Transfer limit exceeded for this card.",
    },
    -5031: {
        "message_key": "card_expired",
        "message": "Card has expired.",
    },
    -5030: {
        "message_key": "daily_limit_exceeded",
        "message": "Daily payment limit exceeded for this card.",
    },
    -5027: {
        "message_key": "single_transaction_limit_exceeded",
        "message": "Payment amount exceeds the single transaction limit.",
    },
    -5025: {
        "message_key": "card_not_individual",
        "message": "Payment not allowed. Card is not issued to an individual.",
    },
    -5023: {
        "message_key": "invalid_card",
        "message": "Invalid card number or card is not valid.",
    },
    -5022: {
        "message_key": "invalid_expiry_date",
        "message": "Invalid card expiration date. Please contact support.",
    },
    -5020: {
        "message_key": "card_blocked",
        "message": "Card is blocked by the bank. Please contact your bank.",
    },
    -5017: {
        "message_key": "insufficient_funds",
        "message": "Insufficient funds on the UZKART account.",
    },
}


class ClickClient:
    def __init__(self):
        self.base_url = settings.CLICK_API_BASE_URL.rstrip("/")
        self.service_id = settings.CLICK_SERVICE_ID
        self.merchant_user_id = settings.CLICK_MERCHANT_USER_ID
        self.secret_key = settings.CLICK_SECRET_KEY
        self.timeout = getattr(settings, "CLICK_TIMEOUT", 20)

    def _get_auth_header(self):
        timestamp = str(int(time.time()))
        digest = hashlib.sha1(f"{timestamp}{self.secret_key}".encode()).hexdigest()
        return f"{self.merchant_user_id}:{digest}:{timestamp}"

    def _get_headers(self):
        return {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "Auth": self._get_auth_header(),
        }

    def _request(self, method, path, json_data=None):
        url = f"{self.base_url}/{path.lstrip('/')}"

        response = requests.request(
            method=method,
            url=url,
            json=json_data,
            headers=self._get_headers(),
            timeout=self.timeout,
        )

        if response.status_code != 200:
            error_note = response.get("error_note", "Click API error.")
            raise ClickAPIException(
                message=error_note,
                message_key="click_api_error",
            )

        data = response.json()

        return data

    def create_card_token(self, *, card_number, expire_date, temporary=0):
        data = self._request(
            "POST",
            "card_token/request",
            {
                "service_id": self.service_id,
                "card_number": card_number,
                "expire_date": expire_date,
                "temporary": temporary,
            },
        )

        if not data.get("card_token"):
            raise ClickAPIException(
                message=data.get("error_note", "Failed to create card token."),
                message_key="click_card_token_error",
            )

        return data

    def verify_card_token(self, *, card_token, sms_code):
        data = self._request(
            "POST",
            "card_token/verify",
            {
                "service_id": self.service_id,
                "card_token": card_token,
                "sms_code": sms_code,
            },
        )

        if not data.get("card_number"):
            raise ClickAPIException(
                message=data.get("error_note", "Failed to verify card token."),
                message_key="click_card_verify_error",
            )

        return data

    def pay_with_token(self, *, card_token, amount, transaction_parameter):
        data = self._request(
            "POST",
            "card_token/payment",
            {
                "service_id": int(self.service_id),
                "card_token": card_token,
                "amount": float(amount),
                "transaction_parameter": transaction_parameter,
            },
        )

        error_code = data.get("error_code", -1000)

        if error_code < 0:
            payment_status = int(data.get("payment_status", -1000))

            message = PAYMENT_ERROR_CODES.get(
                payment_status, {"message": "Payment failed."}
            )["message"]

            message_key = PAYMENT_ERROR_CODES.get(
                payment_status, {"message_key": "click_payment_failed"}
            )["message_key"]

            if message_key == "click_payment_failed":
                message = data.get("error_note", "Payment failed.")
                message_key = "click_payment_failed"

            raise PaymentException(
                message=message, message_key=message_key, errors=data
            )

        payment_status = int(data.get("payment_status", -1000))

        if payment_status != 2:
            payment_id = data.get("payment_id", -1000)
            data = self.get_payment_status(payment_id)
            payment_status = int(data.get("payment_status", -1000))

            if payment_status < 0:
                message = PAYMENT_ERROR_CODES.get(
                    payment_status, {"message": "Payment failed."}
                )["message"]

                message_key = PAYMENT_ERROR_CODES.get(
                    payment_status, {"message_key": "click_payment_failed"}
                )["message_key"]

                if message_key == "click_payment_failed":
                    message = data.get("error_note", "Payment failed.")
                    message_key = "click_payment_failed"

                raise PaymentException(
                    message=message, message_key=message_key, errors=data
                )

        return data

    def delete_card_token(self, *, card_token):
        return self._request(
            "DELETE",
            f"card_token/{self.service_id}/{card_token}",
        )

    def get_payment_status(self, payment_id: str | int):
        return self._request(
            "GET",
            f"payment/status/{self.service_id}/{payment_id}",
        )
