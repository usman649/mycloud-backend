from apps.abstraction.base_model import CreatedUpdatedAbstractModel
from django.db import models

class Price(CreatedUpdatedAbstractModel):
    class Status(models.TextChoices):
        FREE = "free", "Free"
        MONTHLY = "monthly", "Monthly"
        YEARLY = "yearly", "Yearly"
        LIFETIME = "lifetime", "Lifetime"
    name = models.CharField(max_length=500,null=True)
    number = models.FloatField()
    status = models.CharField(choices=Status.choices,max_length=20,null=True)

    def __str__(self):
        return f"{self.number}"

    class Meta:
        ordering = ["-created_at"]

class PriceDescription(CreatedUpdatedAbstractModel):
    price = models.ForeignKey(Price, on_delete=models.CASCADE,blank=True, null=True)
    name = models.CharField(max_length=500)

class Contact(CreatedUpdatedAbstractModel):
    email = models.EmailField(null=True)
    theme = models.CharField(max_length=500, null=True)
    message = models.TextField()