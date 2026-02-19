from django.contrib.auth.hashers import identify_hasher, make_password
from django.db import models

from apps.abstraction.base_model import CreatedUpdatedAbstractModel


class User(CreatedUpdatedAbstractModel):
    pass
