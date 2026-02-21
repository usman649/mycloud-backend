from django.contrib.auth.hashers import identify_hasher, make_password, check_password
from django.db import models

from apps.abstraction.base_model import CreatedUpdatedAbstractModel
from apps.authentication.utils.otp import validate_number
from apps.authentication.api.v1.business_logic.user_manager import UserManager

class User(CreatedUpdatedAbstractModel):
    full_name = models.CharField(max_length=255)
    phone_number = models.CharField(max_length=14, validators=[validate_number])
    password = models.CharField()
    verified = models.BooleanField(default=False)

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
    


