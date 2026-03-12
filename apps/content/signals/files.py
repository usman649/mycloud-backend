from django.conf import settings
from django.db.models.signals import post_delete
from django.dispatch import receiver

from apps.content.minio_service import minio_client
from apps.content.models import File


@receiver(post_delete, sender=File)
def delete_file_from_minio(sender, instance, **kwargs):
    if instance.minio_path:
        try:
            minio_client.remove_object(
                bucket_name=settings.MINIO_BUCKET, object_name=instance.minio_path
            )
            minio_client.remove_object(
                bucket_name=settings.MINIO_BUCKET,
                object_name=f"{instance.minio_path}.info",
            )
        except Exception:
            return
