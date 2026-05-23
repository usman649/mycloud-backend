import os

import requests

from apps.core.exceptions import (
    EskizServiceUnavailableException,
    IncorrectPhoneNumberException,
)


def authenticate():
    response = requests.post(
        f"{os.getenv('ESKIZ_BASE_URL', '')}/auth/login",
        data={
            "email": os.getenv("ESKIZ_EMAIL", ""),
            "password": os.getenv("ESKIZ_PASSWORD", ""),
        },
    )

    if response.status_code >= 500:
        raise EskizServiceUnavailableException()

    response.raise_for_status()
    return response.json()["data"]["token"]


def send_sms(phone, code, is_reset=False):
    c = str(code)
    token = authenticate()

    phone = phone.strip().lstrip("+")
    if phone.startswith("998") and len(phone) == 12 and phone.isdigit():
        pass
    elif len(phone) == 9 and phone.isdigit():
        phone = "998" + phone
    else:
        raise IncorrectPhoneNumberException(
            "Phone must be in +998XXXXXXXXX or 998XXXXXXXXX format"
        )

    headers = {"Authorization": f"Bearer {token}"}
    if is_reset is False:
        data = {
            "mobile_phone": phone,
            "message": "MyCloud platformasida ro‘yxatdan o'tish uchun tasdiqlash kodi: "
            + c,
            "from": "4546",
        }
    else:
        data = {
            "mobile_phone": phone,
            "message": "MyCloud platformasida parolni tiklash uchun tasdiqlash kodi: "
            + c,
            "from": "4546",
        }

    response = requests.post(
        f"{os.getenv('ESKIZ_BASE_URL')}/message/sms/send", headers=headers, data=data
    )

    if response.status_code == 400:
        raise IncorrectPhoneNumberException(message="Phone must be correct")
    elif response.status_code >= 500:
        raise EskizServiceUnavailableException()

    response.raise_for_status()

    return response.json()
