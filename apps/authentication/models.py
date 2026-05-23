import uuid

from django.contrib.auth.hashers import check_password, identify_hasher, make_password
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.db import models

from apps.authentication.api.v1.business_logic.user_manager import UserManager
from apps.authentication.utils.otp import validate_number


class User(AbstractBaseUser, PermissionsMixin):
    full_name = models.CharField(max_length=255)
    username = models.CharField(
        max_length=100, unique=True, default=uuid.uuid4, editable=False
    )
    phone_number = models.CharField(max_length=14, validators=[validate_number])
    image = models.FileField(upload_to="users/images/", blank=True, null=True)
    password = models.CharField()
    verified = models.BooleanField(default=False)
    is_blocked = models.BooleanField(default=False)
    is_staff = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True, null=True)
    updated_at = models.DateTimeField(auto_now=True, null=True)

    USERNAME_FIELD = "username"
    REQUIRED_FIELDS = []

    objects = UserManager()

    def __str__(self):
        return self.full_name

    def set_password(self, raw_password: str) -> None:
        self.password = make_password(raw_password)

    def check_password(self, raw_password: str) -> bool:
        return check_password(raw_password, self.password)

    def save(self, *args, **kwargs):
        if self.password:
            try:
                identify_hasher(self.password)
            except Exception:
                self.set_password(self.password)
        super().save(*args, **kwargs)

    class Meta:
        ordering = ["-created_at"]
