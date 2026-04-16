import hashlib
import time

import requests
from django.conf import settings

from apps.core.exceptions import ClickAPIException, PaymentException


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

        error_code = data.get("error_code", 1)
        if error_code != 0:
            raise PaymentException(
                message=data.get("error_note", "Payment failed."),
                message_key="click_payment_failed",
            )

        return data

    def delete_card_token(self, *, card_token):
        return self._request(
            "DELETE",
            f"card_token/{self.service_id}/{card_token}",
        )

    def get_payment_status(self, *, payment_id):
        return self._request(
            "GET",
            f"payment/status/{self.service_id}/{payment_id}",
        )

    def get_payment_status_by_mti(self, *, merchant_trans_id, payment_date):
        return self._request(
            "GET",
            f"payment/status_by_mti/{self.service_id}/{merchant_trans_id}/{payment_date}",
        )
