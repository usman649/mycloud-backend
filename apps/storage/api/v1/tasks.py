from celery import shared_task

from apps.storage.api.v1.business_logic.subscription import (
    expire_last_subscriptions_and_block_users,
)


@shared_task
def expire_subscriptions_and_block_users_task():
    return expire_last_subscriptions_and_block_users()
