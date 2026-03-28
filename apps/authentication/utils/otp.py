import json
import random
import re
import uuid

import redis
import requests
from rest_framework.exceptions import ValidationError

from apps.core.exceptions import (
    InvalidAuthCredentialsException,
    InvalidObjectException,
    ObjectNotFoundException,
    TryAgainException,
)
from config import settings

redis_client = redis.StrictRedis(
    host=settings.REDIS_HOST,
    port=settings.REDIS_PORT,
    db=settings.REDIS_DB,
    decode_responses=True,
)


def send_notification(message: str) -> None:
    try:
        requests.get(settings.TELEGRAM_API_URL + message)
    except Exception as e:
        raise RuntimeError(f"Failed to send notification: {e}") from e


def validate_number(value):
    if not re.match(r"^\+998\d{9}$", value):
        raise ValidationError("Please enter uzbek number")

    return value


def resend_otp(user_id):
    request_count_key = f"otp_resend_count:{user_id}"
    request_count = redis_client.get(request_count_key)

    if request_count and int(request_count) >= 3:
        ttl = redis_client.ttl(request_count_key)
        raise TryAgainException(
            message="You have reached the maximum number of OTP requests. "
            "Please try again later.",
            errors={"retry_after_hours": (ttl // 60) // 60},
        )

    old_otp_key = redis_client.get(f"otp_key:{user_id}")
    if old_otp_key:
        old_otp_ttl = redis_client.ttl(f"otp:{old_otp_key}")
        time_passed = settings.OTP_EXPIRY - old_otp_ttl

        if time_passed < 60:
            raise TryAgainException(
                message="Your previous OTP is still valid."
                "Please wait before requesting a new one.",
                errors={
                    "retry_after_seconds": 60 - time_passed
                },  # how many seconds left to wait
            )

        redis_client.delete(f"otp:{old_otp_key}")
        redis_client.delete(f"otp_key:{user_id}")

    otp_code = random.randint(100000, 999999)
    otp_key = str(uuid.uuid4())

    data = json.dumps({"user_id": user_id, "otp_code": otp_code})
    expires_at = settings.OTP_EXPIRY

    redis_client.setex(f"otp:{otp_key}", expires_at, data)
    redis_client.setex(f"otp_key:{user_id}", expires_at, otp_key)

    redis_client.incr(request_count_key)
    if int(redis_client.get(request_count_key)) == 1:
        redis_client.expire(request_count_key, 43200)

    return otp_code, otp_key, expires_at


def generate_and_store_otp(user_id):
    request_count_key = f"otp_send_count:{user_id}"
    request_count = redis_client.get(request_count_key)

    if request_count and int(request_count) >= 3:
        ttl = redis_client.ttl(request_count_key)
        raise TryAgainException(
            message="You have reached the maximum number of OTP requests."
            " Please try again later.",
            errors={"retry_after_hours": (ttl // 60) // 60},
        )

    otp_code = random.randint(100000, 999999)
    otp_key = str(uuid.uuid4())

    data = json.dumps({"user_id": user_id, "otp_code": otp_code})
    expires_at = settings.OTP_EXPIRY

    redis_client.setex(f"otp:{otp_key}", expires_at, data)

    redis_client.setex(f"otp_key:{user_id}", expires_at, otp_key)

    redis_client.incr(request_count_key)
    if int(redis_client.get(request_count_key)) == 1:
        redis_client.expire(request_count_key, 43200)

    return otp_code, otp_key, expires_at


def verify_and_delete_otp(otp_key, entered_otp):
    stored_data = redis_client.get(f"otp:{otp_key}")
    if not stored_data:
        raise ObjectNotFoundException(message="OTP key not found.")

    data = json.loads(stored_data)
    user_id = data["user_id"]
    otp_code = data["otp_code"]
    count_attempts = data.get("count_attempts", 0)

    if count_attempts > 2:
        raise TryAgainException(
            message="You have reached the 3 number of OTP verification attempts."
            " Please request a new OTP."
        )

    data["count_attempts"] = count_attempts + 1
    ttl = redis_client.ttl(f"otp:{otp_key}")
    redis_client.setex(f"otp:{otp_key}", ttl, json.dumps(data))

    if otp_code != entered_otp:
        raise InvalidAuthCredentialsException(message="Incorrect OTP code.")

    if ttl <= 0:
        raise InvalidObjectException(
            message="OTP has expired. Please request a new OTP."
        )

    redis_client.delete(f"otp:{otp_key}")
    redis_client.delete(f"otp_key:{user_id}")

    return user_id


def verify_otp(otp_key, entered_otp):
    stored_data = redis_client.get(f"otp:{otp_key}")
    if not stored_data:
        raise ObjectNotFoundException(message="OTP key not found.")

    data = json.loads(stored_data)
    otp_code = data["otp_code"]
    count_attempts = data.get("count_attempts", 0)

    if count_attempts > 2:
        raise TryAgainException(
            message="You have reached the 3 number of OTP verification attempts."
            " Please request a new OTP."
        )

    data["count_attempts"] = count_attempts + 1
    ttl = redis_client.ttl(f"otp:{otp_key}")
    redis_client.setex(f"otp:{otp_key}", ttl, json.dumps(data))

    if ttl <= 0:
        raise InvalidObjectException(
            message="OTP has expired. Please request a new OTP."
        )

    if otp_code != entered_otp:
        raise InvalidAuthCredentialsException(message="Incorrect OTP code.")


def delete_otp(otp_key):
    stored_data = redis_client.get(f"otp:{otp_key}")
    if not stored_data:
        raise ObjectNotFoundException(message="OTP key not found.")

    data = json.loads(stored_data)
    user_id = data["user_id"]

    redis_client.delete(f"otp:{otp_key}")
    redis_client.delete(f"otp_key:{user_id}")

    return user_id
