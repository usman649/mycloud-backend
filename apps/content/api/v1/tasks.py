import contextlib
import json
import logging
import os
import subprocess
import tempfile
from datetime import UTC, datetime, timedelta

from celery import shared_task
from django.conf import settings
from PIL import ExifTags, Image, ImageOps, UnidentifiedImageError

from apps.content.minio_service import minio_client
from apps.content.models import File

logger = logging.getLogger(__name__)

THUMB_SIZE = (400, 400)
THUMB_QUALITY = 75
THUMB_CONTENT_TYPE = "image/jpeg"

IMAGE_PREVIEW_MAX_SIZE = (2560, 2560)
IMAGE_PREVIEW_QUALITY = 85
IMAGE_PREVIEW_CONTENT_TYPE = "image/webp"

EXIF_TAGS = {v: k for k, v in ExifTags.TAGS.items()}

Image.MAX_IMAGE_PIXELS = 178_000_000


# =========================================================
# Generic helpers
# =========================================================


def _get_file(file_id: str) -> File | None:
    return File.objects.filter(id=file_id).first()


def _is_image(file_obj: File) -> bool:
    return (file_obj.mime_type or "").startswith("image/")


def _is_video(file_obj: File) -> bool:
    return (file_obj.mime_type or "").startswith("video/")


def _build_thumbnail_path(file_obj: File) -> str:
    prefix = "videos" if _is_video(file_obj) else "images"
    return f"thumbnails/{prefix}/{file_obj.id}.jpg"


def _build_image_preview_path(file_obj: File) -> str:
    return f"previews/images/{file_obj.id}.webp"


def _remove_file_safely(path: str | None) -> None:
    if path and os.path.exists(path):
        with contextlib.suppress(OSError):
            os.remove(path)


def _create_temp_file(suffix: str) -> str:
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        return tmp.name


def _download_from_minio(object_name: str, target_path: str) -> None:
    minio_client.fget_object(
        bucket_name=settings.MINIO_BUCKET,
        object_name=object_name,
        file_path=target_path,
    )


def _get_presigned_get_url(object_name: str, expires_minutes: int | None = None) -> str:
    expires_minutes = expires_minutes or getattr(
        settings,
        "MINIO_INTERNAL_PRESIGNED_URL_EXPIRES_MINUTES",
        30,
    )
    return minio_client.presigned_get_object(
        bucket_name=settings.MINIO_BUCKET,
        object_name=object_name,
        expires=timedelta(minutes=expires_minutes),
    )


def _upload_file_to_minio(
    *,
    object_name: str,
    file_path: str,
    content_type: str,
) -> None:
    minio_client.fput_object(
        bucket_name=settings.MINIO_BUCKET,
        object_name=object_name,
        file_path=file_path,
        content_type=content_type,
    )


def _upload_thumbnail_to_minio(file_obj: File, thumb_path: str) -> str:
    object_name = _build_thumbnail_path(file_obj)
    _upload_file_to_minio(
        object_name=object_name,
        file_path=thumb_path,
        content_type=THUMB_CONTENT_TYPE,
    )
    return object_name


def _upload_image_preview_to_minio(file_obj: File, preview_path: str) -> str:
    object_name = _build_image_preview_path(file_obj)
    _upload_file_to_minio(
        object_name=object_name,
        file_path=preview_path,
        content_type=IMAGE_PREVIEW_CONTENT_TYPE,
    )
    return object_name


def _update_thumbnail_path(file_id: str, thumbnail_minio_path: str) -> None:
    File.objects.filter(id=file_id).update(thumbnail_path=thumbnail_minio_path)


def _update_captured_at(file_id: str, captured_at: datetime | None) -> None:
    if captured_at:
        File.objects.filter(id=file_id).update(captured_at=captured_at)


def _set_preview_processing(file_id: str) -> None:
    File.objects.filter(id=file_id).update(
        preview_status=File.PreviewStatus.PROCESSING,
    )


def _set_preview_failed(file_id: str) -> None:
    File.objects.filter(id=file_id).update(
        preview_status=File.PreviewStatus.FAILED,
    )


def _set_preview_completed(
    file_id: str,
    preview_path: str,
    preview_mime_type: str,
    preview_type: str,
    preview_meta: dict | None = None,
) -> None:
    File.objects.filter(id=file_id).update(
        preview_status=File.PreviewStatus.COMPLETED,
        preview_path=preview_path,
        preview_mime_type=preview_mime_type,
        preview_type=preview_type,
        preview_meta=preview_meta or {},
    )


# =========================================================
# Datetime extraction
# =========================================================


def _parse_exif_datetime(value: str | None) -> datetime | None:
    if not value:
        return None

    try:
        dt = datetime.strptime(value, "%Y:%m:%d %H:%M:%S")
        return dt.replace(tzinfo=UTC)
    except Exception:
        return None


def _parse_iso_datetime(value: str | None) -> datetime | None:
    if not value:
        return None

    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            return dt.replace(tzinfo=UTC)
        return dt.astimezone(UTC)
    except Exception:
        return None


def _extract_image_captured_at(source_path: str) -> datetime | None:
    with Image.open(source_path) as img:
        exif = img.getexif()
        if not exif:
            return None

        for field_name in ("DateTimeOriginal", "DateTimeDigitized", "DateTime"):
            tag_id = EXIF_TAGS.get(field_name)
            if not tag_id:
                continue

            value = exif.get(tag_id)
            captured_at = _parse_exif_datetime(value)
            if captured_at:
                return captured_at

    return None


def _extract_video_captured_at_from_probe(probe: dict) -> datetime | None:
    format_tags = probe.get("format", {}).get("tags", {})
    captured_at = _parse_iso_datetime(format_tags.get("creation_time"))
    if captured_at:
        return captured_at

    for stream in probe.get("streams", []):
        stream_tags = stream.get("tags", {})
        captured_at = _parse_iso_datetime(stream_tags.get("creation_time"))
        if captured_at:
            return captured_at

    return None


# =========================================================
# Image processing
# =========================================================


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


def _process_image_to_preview_webp(source_path: str, output_path: str) -> None:
    with Image.open(source_path) as img:
        img = ImageOps.exif_transpose(img)

        if img.mode not in ("RGB", "RGBA"):
            img = img.convert("RGBA" if "transparency" in img.info else "RGB")

        img.thumbnail(IMAGE_PREVIEW_MAX_SIZE, Image.Resampling.LANCZOS)

        img.save(
            output_path,
            format="WEBP",
            quality=IMAGE_PREVIEW_QUALITY,
            method=4,
            optimize=True,
        )


# =========================================================
# ffprobe / ffmpeg
# =========================================================


def _probe_media(source: str) -> dict:
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_streams",
            "-show_format",
            "-print_format",
            "json",
            source,
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(result.stdout)


def _get_video_stream(probe: dict) -> dict | None:
    return next(
        (
            stream
            for stream in probe.get("streams", [])
            if stream.get("codec_type") == "video"
        ),
        None,
    )


def _get_video_dimensions(video_stream: dict) -> tuple[int, int]:
    width = int(video_stream.get("width") or 0)
    height = int(video_stream.get("height") or 0)

    if not width or not height:
        raise ValueError("Invalid source resolution")

    return width, height


def _build_ffmpeg_thumbnail_command(source: str, thumb_path: str) -> list[str]:
    return [
        "ffmpeg",
        "-y",
        "-nostdin",
        "-hide_banner",
        "-threads",
        "1",
        "-ss",
        "00:00:02",
        "-i",
        source,
        "-frames:v",
        "1",
        "-vf",
        "scale=400:400:force_original_aspect_ratio=increase,crop=400:400",
        "-q:v",
        "4",
        thumb_path,
    ]


def _run_subprocess(cmd: list[str], timeout: int | None = None) -> None:
    subprocess.run(
        cmd,
        check=True,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


# =========================================================
# Tasks
# =========================================================


@shared_task(
    bind=True,
    max_retries=3,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_jitter=True,
    retry_kwargs={"countdown": 10},
    queue="light",
)
def process_image_pipeline(self, file_id: str):
    file_obj = _get_file(file_id)
    if not file_obj or not _is_image(file_obj) or not file_obj.minio_path:
        return

    source_path = _create_temp_file(".img")
    thumb_path = _create_temp_file(".jpg")
    preview_path = _create_temp_file(".webp")

    _set_preview_processing(file_id)

    try:
        _download_from_minio(file_obj.minio_path, source_path)

        try:
            captured_at = _extract_image_captured_at(source_path)
            _update_captured_at(file_id, captured_at)
        except Exception:
            logger.exception(
                "Failed to extract captured_at for image file_id=%s",
                file_id,
            )

        try:
            _process_image_to_400x400_jpeg(source_path, thumb_path)
            thumbnail_minio_path = _upload_thumbnail_to_minio(file_obj, thumb_path)
            _update_thumbnail_path(file_id, thumbnail_minio_path)
        except Exception:
            logger.exception(
                "Failed to generate thumbnail for image file_id=%s",
                file_id,
            )

        _process_image_to_preview_webp(source_path, preview_path)
        preview_minio_path = _upload_image_preview_to_minio(file_obj, preview_path)

        _set_preview_completed(
            file_id=file_id,
            preview_path=preview_minio_path,
            preview_mime_type=IMAGE_PREVIEW_CONTENT_TYPE,
            preview_type="image",
            preview_meta={
                "source": "generated",
                "format": "webp",
            },
        )

    except UnidentifiedImageError:
        _set_preview_failed(file_id)
        logger.exception("Unsupported or broken image file_id=%s", file_id)
        raise
    except Exception:
        _set_preview_failed(file_id)
        logger.exception("Image pipeline failed for file_id=%s", file_id)
        raise
    finally:
        _remove_file_safely(source_path)
        _remove_file_safely(thumb_path)
        _remove_file_safely(preview_path)


@shared_task(
    bind=True,
    max_retries=2,
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_jitter=True,
    retry_kwargs={"countdown": 10},
    rate_limit="12/m",
    queue="video",
)
def process_video_pipeline(self, file_id: str):
    file_obj = _get_file(file_id)
    if not file_obj or not _is_video(file_obj) or not file_obj.minio_path:
        return

    thumb_path = _create_temp_file(".jpg")
    _set_preview_processing(file_id)

    try:
        source_url = _get_presigned_get_url(file_obj.minio_path)

        probe = _probe_media(source_url)

        video_stream = _get_video_stream(probe)
        if not video_stream:
            raise ValueError("Video stream not found")

        source_width, source_height = _get_video_dimensions(video_stream)

        try:
            captured_at = _extract_video_captured_at_from_probe(probe)
            _update_captured_at(file_id, captured_at)
        except Exception:
            logger.exception(
                "Failed to extract captured_at for video file_id=%s",
                file_id,
            )

        try:
            cmd = _build_ffmpeg_thumbnail_command(source_url, thumb_path)
            _run_subprocess(cmd, timeout=180)
            thumbnail_minio_path = _upload_thumbnail_to_minio(file_obj, thumb_path)
            _update_thumbnail_path(file_id, thumbnail_minio_path)
        except Exception:
            logger.exception(
                "Failed to generate thumbnail for video file_id=%s",
                file_id,
            )

        _set_preview_completed(
            file_id=file_id,
            preview_path=file_obj.minio_path,
            preview_mime_type=file_obj.mime_type or "video/mp4",
            preview_type="video",
            preview_meta={
                "source": "original",
                "source_width": source_width,
                "source_height": source_height,
            },
        )

    except Exception:
        _set_preview_failed(file_id)
        logger.exception("Video pipeline failed for file_id=%s", file_id)
        raise
    finally:
        _remove_file_safely(thumb_path)
