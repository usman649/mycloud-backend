from apps.storage.api.v1.business_logic.subscription import get_free_plan
from apps.storage.models import UserStorage


def get_user_storage(user):
    storage = (
        UserStorage.objects.filter(user=user).select_related("current_plan").first()
    )
    if storage:
        return storage

    free_plan = get_free_plan()

    return UserStorage.objects.create(
        user=user,
        current_plan=free_plan,
        storage_limit=free_plan.storage,
        used_storage=0,
    )
