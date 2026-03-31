from apps.abstraction.base_model import CreatedUpdatedAbstractModel
from django.db import models

class Plan(CreatedUpdatedAbstractModel):
    class Status(models.TextChoices):
        FREE = "free", "Free"
        MONTHLY = "monthly", "Monthly"
        YEARLY = "yearly", "Yearly"
        LIFETIME = "lifetime", "Lifetime"
    name = models.CharField(max_length=500)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(choices=Status.choices, max_length=20, default=Status.FREE)
    storage = models.BigIntegerField(default=0)


    def __str__(self):
        return f"{self.name}"

    class Meta:
        ordering = ["-created_at"]

class PlanItem(CreatedUpdatedAbstractModel):
    plan = models.ForeignKey("core.Plan", on_delete=models.CASCADE,related_name="items")
    feature = models.CharField(max_length=500)

    def __str__(self):
        return self.feature

class Contact(CreatedUpdatedAbstractModel):
    email = models.EmailField()
    theme = models.CharField(max_length=500)
    message = models.TextField()

    def __str__(self):
        return self.email