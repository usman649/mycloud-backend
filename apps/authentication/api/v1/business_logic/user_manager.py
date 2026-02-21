from typing import Optional, Dict

from django.contrib.auth.models import BaseUserManager, User
from rest_framework_simplejwt.tokens import RefreshToken

class UserManager(BaseUserManager):
    def authenticate(self, phone_number: str, password: str) -> Optional[User]:
        user = self.filter(phone_number=phone_number, verified=True).first()
        if user and user.check_password(password):
            return user

        return None

    @staticmethod
    def get_tokens_for_user(user: User) -> Dict[str, str]:
        refresh = RefreshToken.for_user(user)
        return {
            "access_token": str(refresh.access_token),
            "refresh_token": str(refresh),
        }