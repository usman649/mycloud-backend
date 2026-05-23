from django.db import models

from apps.abstraction.base_model import CreatedUpdatedAbstractModel


class Contact(CreatedUpdatedAbstractModel):
    email = models.EmailField()
    theme = models.CharField(max_length=500)
    message = models.TextField()

    def __str__(self):
        return self.email
