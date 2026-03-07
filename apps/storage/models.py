from django.db import models

from apps.abstraction.base_model import CreatedUpdatedAbstractModel


class UserStorage(CreatedUpdatedAbstractModel):
    user = models.OneToOneField(
        "authentication.User", on_delete=models.CASCADE, related_name="storage"
    )

    storage_limit = models.BigIntegerField(default=100 * 1024**3)  # 100GB
    used_storage = models.BigIntegerField(default=0)
