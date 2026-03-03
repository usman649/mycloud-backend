import subprocess
import tempfile

from celery import shared_task
from django.conf import settings
from PIL import Image

from apps.content.minio_service import minio_client
from apps.content.models import File


@shared_task(
    bind=True,
    max_retries=3,
)
def generate_video_thumbnail(self, file_id):
    file = File.objects.filter(id=file_id).first()
    if not file:
        return

    if not file.mime_type.startswith("video/"):
        return

    with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp_video:
        minio_client.fget_object(
            bucket_name=settings.MINIO_BUCKET,
            object_name=file.minio_path,
            file_path=tmp_video.name,
        )
        video_path = tmp_video.name

    with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp_thumb:
        thumb_path = tmp_thumb.name

    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-ss",
            "00:00:01",
            "-i",
            video_path,
            "-vframes",
            "1",
            "-q:v",
            "20",
            thumb_path,
        ],
        check=True,
        capture_output=True,
    )

    thumbnail_minio_path = f"{file.id}.jpg"
    minio_client.fput_object(
        bucket_name=settings.MINIO_BUCKET,
        object_name=thumbnail_minio_path,
        file_path=thumb_path,
        content_type="image/jpeg",
    )

    File.objects.filter(id=file_id).update(thumbnail_path=thumbnail_minio_path)


@shared_task(bind=True, max_retries=3)
def generate_image_thumbnail(self, file_id):
    file = File.objects.filter(id=file_id).first()
    if not file:
        return

    if not file.mime_type.startswith("image/"):
        return

    with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp_image:
        minio_client.fget_object(
            bucket_name=settings.MINIO_BUCKET,
            object_name=file.minio_path,
            file_path=tmp_image.name,
        )
        image_path = tmp_image.name

    with Image.open(image_path) as img:
        img = img.convert("RGB")
        img.thumbnail((400, 400))

        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp_thumb:
            thumb_path = tmp_thumb.name

        img.save(
            thumb_path,
            format="JPEG",
            quality=60,
            optimize=True,
        )

        thumbnail_minio_path = f"{file.id}.jpg"

        minio_client.fput_object(
            bucket_name=settings.MINIO_BUCKET,
            object_name=thumbnail_minio_path,
            file_path=thumb_path,
            content_type="image/jpeg",
        )

        File.objects.filter(id=file_id).update(thumbnail_path=thumbnail_minio_path)
