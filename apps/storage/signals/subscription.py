from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.authentication.models import User
from apps.storage.api.v1.business_logic.subscription import (
    create_default_free_subscription_for_user,
)


@receiver(post_save, sender=User)
def create_free_plan_for_new_user(sender, instance, created, **kwargs):
    if created:
        create_default_free_subscription_for_user(instance)
