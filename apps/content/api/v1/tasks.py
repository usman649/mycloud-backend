import contextlib
import os
import subprocess
import tempfile
from datetime import timedelta

from celery import shared_task
from django.conf import settings
from PIL import Image, ImageOps, UnidentifiedImageError

from apps.content.minio_service import minio_client
from apps.content.models import File

THUMB_SIZE = (400, 400)
THUMB_QUALITY = 75
THUMB_CONTENT_TYPE = "image/jpeg"

Image.MAX_IMAGE_PIXELS = 500_000_000


def _build_thumbnail_path(file_obj: File) -> str:
    if file_obj.mime_type.startswith("video/"):
        return f"thumbnails/videos/{file_obj.id}.jpg"
    return f"thumbnails/images/{file_obj.id}.jpg"


def _remove_file_safely(path: str | None) -> None:
    if path and os.path.exists(path):
        with contextlib.suppress(OSError):
            os.remove(path)


def _upload_thumbnail_to_minio(file_obj: File, thumb_path: str) -> str:
    thumbnail_minio_path = _build_thumbnail_path(file_obj)

    minio_client.fput_object(
        bucket_name=settings.MINIO_BUCKET,
        object_name=thumbnail_minio_path,
        file_path=thumb_path,
        content_type=THUMB_CONTENT_TYPE,
    )

    return thumbnail_minio_path


def _update_thumbnail_path(file_id: int, thumbnail_minio_path: str) -> None:
    File.objects.filter(id=file_id).update(
        thumbnail_path=thumbnail_minio_path,
    )


def _flatten_to_rgb(img: Image.Image) -> Image.Image:
    if img.mode in ("RGBA", "LA"):
        background = Image.new("RGB", img.size, (255, 255, 255))
        rgba = img.convert("RGBA")
        background.paste(rgba, mask=rgba.getchannel("A"))
        return background

    if img.mode == "P" and "transparency" in img.info:
        background = Image.new("RGB", img.size, (255, 255, 255))
        rgba = img.convert("RGBA")
        background.paste(rgba, mask=rgba.getchannel("A"))
        return background

    return img.convert("RGB")


def _process_image_to_400x400_jpeg(source_path: str, output_path: str) -> None:
    with Image.open(source_path) as img:
        img = ImageOps.exif_transpose(img)
        img = _flatten_to_rgb(img)

        img = ImageOps.fit(
            img,
            THUMB_SIZE,
            method=Image.Resampling.LANCZOS,
            centering=(0.5, 0.5),
        )

        img.save(
            output_path,
            format="JPEG",
            quality=THUMB_QUALITY,
            optimize=True,
            progressive=True,
        )


@shared_task(bind=True, max_retries=3)
def generate_image_thumbnail(self, file_id: int):
    file_obj = File.objects.filter(id=file_id).first()
    if not file_obj:
        return

    if not file_obj.mime_type or not file_obj.mime_type.startswith("image/"):
        return

    source_path = None
    thumb_path = None

    try:
        with tempfile.NamedTemporaryFile(
            suffix=".img",
            delete=False,
        ) as tmp_source:
            source_path = tmp_source.name

        with tempfile.NamedTemporaryFile(
            suffix=".jpg",
            delete=False,
        ) as tmp_thumb:
            thumb_path = tmp_thumb.name

        minio_client.fget_object(
            bucket_name=settings.MINIO_BUCKET,
            object_name=file_obj.minio_path,
            file_path=source_path,
        )

        _process_image_to_400x400_jpeg(
            source_path=source_path,
            output_path=thumb_path,
        )

        thumbnail_minio_path = _upload_thumbnail_to_minio(
            file_obj=file_obj,
            thumb_path=thumb_path,
        )
        _update_thumbnail_path(
            file_id=file_id,
            thumbnail_minio_path=thumbnail_minio_path,
        )

    except UnidentifiedImageError as e:
        raise self.retry(
            exc=Exception(
                f"Unsupported or broken image file: {e}",
            ),
            countdown=10,
        ) from e
    except Exception as e:
        raise self.retry(
            exc=e,
            countdown=10,
        ) from e
    finally:
        _remove_file_safely(source_path)
        _remove_file_safely(thumb_path)


@shared_task(bind=True, max_retries=3)
def generate_video_thumbnail(self, file_id: int):
    file_obj = File.objects.filter(id=file_id).first()
    if not file_obj:
        return

    if not file_obj.mime_type or not file_obj.mime_type.startswith("video/"):
        return

    thumb_path = None

    try:
        with tempfile.NamedTemporaryFile(
            suffix=".jpg",
            delete=False,
        ) as tmp_thumb:
            thumb_path = tmp_thumb.name

        video_url = minio_client.presigned_get_object(
            bucket_name=settings.MINIO_BUCKET,
            object_name=file_obj.minio_path,
            expires=timedelta(minutes=30),
        )

        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-ss",
                "00:00:03",
                "-i",
                video_url,
                "-vframes",
                "1",
                "-vf",
                ("scale=400:400:force_original_aspect_ratio=increase,crop=400:400"),
                "-q:v",
                "4",
                thumb_path,
            ],
            check=True,
            capture_output=True,
            text=True,
        )

        thumbnail_minio_path = _upload_thumbnail_to_minio(
            file_obj=file_obj,
            thumb_path=thumb_path,
        )
        _update_thumbnail_path(
            file_id=file_id,
            thumbnail_minio_path=thumbnail_minio_path,
        )

    except subprocess.CalledProcessError as e:
        error_message = e.stderr[:2000] if e.stderr else str(e)
        raise self.retry(
            exc=Exception(f"FFmpeg thumbnail generation failed: {error_message}"),
            countdown=10,
        ) from e
    except Exception as e:
        raise self.retry(
            exc=e,
            countdown=10,
        ) from e
    finally:
        _remove_file_safely(thumb_path)
