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

VIDEO_PREVIEW_MAX_HEIGHT = 1080
VIDEO_PREVIEW_MIME_TYPE = "video/mp4"

EXIF_TAGS = {v: k for k, v in ExifTags.TAGS.items()}

BROWSER_SUPPORTED_VIDEO_MIME_TYPES = {
    "video/mp4",
    "video/webm",
    "video/ogg",
}

Image.MAX_IMAGE_PIXELS = 500_000_000


### HELPER FUNCTIONS


# Captured_at
def _parse_exif_datetime(value: str):
    if not value:
        return None

    try:
        dt = datetime.strptime(value, "%Y:%m:%d %H:%M:%S")
        return dt.replace(tzinfo=UTC)
    except Exception:
        return None


def _parse_iso_datetime(value: str):
    if not value:
        return None

    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except Exception:
        return None


def _extract_image_captured_at(source_path: str):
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


def _extract_video_captured_at_from_probe(probe: dict):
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


def _update_captured_at(file_id: str, captured_at) -> None:
    if captured_at:
        File.objects.filter(id=file_id).update(captured_at=captured_at)


# Thumbnail and preview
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


def _build_video_preview_path(file_obj: File) -> str:
    return f"previews/videos/{file_obj.id}.mp4"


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


def _get_video_duration(probe: dict) -> float:
    value = probe.get("format", {}).get("duration")
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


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


def _upload_video_preview_to_minio(file_obj: File, preview_path: str) -> str:
    object_name = _build_video_preview_path(file_obj)
    _upload_file_to_minio(
        object_name=object_name,
        file_path=preview_path,
        content_type=VIDEO_PREVIEW_MIME_TYPE,
    )
    return object_name


def _update_thumbnail_path(file_id: str, thumbnail_minio_path: str) -> None:
    File.objects.filter(id=file_id).update(thumbnail_path=thumbnail_minio_path)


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
            method=6,
            optimize=True,
        )


def _probe_media(source_path: str) -> dict:
    result = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_streams",
            "-show_format",
            "-print_format",
            "json",
            source_path,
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


def _get_video_preview_height(source_height: int) -> int:
    return min(source_height, VIDEO_PREVIEW_MAX_HEIGHT)


def _build_video_scale_filter(target_height: int) -> str:
    return f"scale=-2:{target_height}:force_original_aspect_ratio=decrease"


def _has_audio_stream(probe: dict) -> bool:
    return any(
        stream.get("codec_type") == "audio" for stream in probe.get("streams", [])
    )


def _should_generate_video_preview(mime_type: str, source_height: int) -> bool:
    return (
        mime_type not in BROWSER_SUPPORTED_VIDEO_MIME_TYPES
        or source_height > VIDEO_PREVIEW_MAX_HEIGHT
    )


def _build_ffmpeg_video_preview_command(
    source_path: str,
    preview_path: str,
    scale_filter: str,
    has_audio: bool,
) -> list[str]:
    cmd = [
        "ffmpeg",
        "-y",
        "-nostdin",
        "-hide_banner",
        "-threads",
        "1",
        "-i",
        source_path,
        "-map",
        "0:v:0",
        "-movflags",
        "+faststart",
        "-vf",
        f"{scale_filter},fps=24",
        "-c:v",
        "libx264",
        "-preset",
        "ultrafast",
        "-crf",
        "32",
        "-pix_fmt",
        "yuv420p",
    ]

    if has_audio:
        cmd.extend(
            [
                "-map",
                "0:a:0?",
                "-c:a",
                "aac",
                "-b:a",
                "96k",
                "-ac",
                "2",
            ]
        )
    else:
        cmd.append("-an")

    cmd.append(preview_path)
    return cmd


def _run_subprocess(cmd: list[str], timeout: int | None = None) -> None:
    subprocess.run(
        cmd,
        check=True,
        capture_output=True,
        text=True,
        timeout=timeout,
    )


### TASKS


@shared_task(bind=True, max_retries=3)
def generate_image_thumbnail(self, file_id: str):
    file_obj = _get_file(file_id)
    if not file_obj or not _is_image(file_obj) or not file_obj.minio_path:
        return

    source_path = _create_temp_file(".img")
    thumb_path = _create_temp_file(".jpg")

    try:
        _download_from_minio(file_obj.minio_path, source_path)
        _process_image_to_400x400_jpeg(source_path, thumb_path)
        thumbnail_minio_path = _upload_thumbnail_to_minio(file_obj, thumb_path)
        _update_thumbnail_path(file_id, thumbnail_minio_path)
    except UnidentifiedImageError as exc:
        raise self.retry(
            exc=Exception(f"Unsupported or broken image file: {exc}"),
            countdown=10,
        ) from exc
    except Exception as exc:
        raise self.retry(exc=exc, countdown=10) from exc
    finally:
        _remove_file_safely(source_path)
        _remove_file_safely(thumb_path)


@shared_task(bind=True, max_retries=3)
def generate_image_preview(self, file_id: str):
    file_obj = _get_file(file_id)
    if not file_obj or not _is_image(file_obj):
        return

    if not file_obj.minio_path:
        _set_preview_failed(file_id)
        return

    source_path = _create_temp_file(".img")
    preview_path = _create_temp_file(".webp")

    _set_preview_processing(file_id)

    try:
        _download_from_minio(file_obj.minio_path, source_path)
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
    except UnidentifiedImageError as exc:
        _set_preview_failed(file_id)
        raise self.retry(
            exc=Exception(f"Unsupported or broken image file: {exc}"),
            countdown=10,
        ) from exc
    except Exception as exc:
        _set_preview_failed(file_id)
        raise self.retry(exc=exc, countdown=10) from exc
    finally:
        _remove_file_safely(source_path)
        _remove_file_safely(preview_path)


@shared_task(bind=True, max_retries=3, rate_limit="6/m")
def generate_video_thumbnail(self, file_id: str):
    file_obj = _get_file(file_id)
    if not file_obj or not _is_video(file_obj) or not file_obj.minio_path:
        return

    thumb_path = _create_temp_file(".jpg")

    try:
        video_url = minio_client.presigned_get_object(
            bucket_name=settings.MINIO_BUCKET,
            object_name=file_obj.minio_path,
            expires=timedelta(minutes=30),
        )

        _run_subprocess(
            [
                "ffmpeg",
                "-y",
                "-nostdin",
                "-hide_banner",
                "-ss",
                "00:00:01",
                "-i",
                video_url,
                "-vframes",
                "1",
                "-vf",
                "scale=400:400:force_original_aspect_ratio=increase,crop=400:400",
                "-q:v",
                "4",
                thumb_path,
            ]
        )

        thumbnail_minio_path = _upload_thumbnail_to_minio(file_obj, thumb_path)
        _update_thumbnail_path(file_id, thumbnail_minio_path)
    except subprocess.CalledProcessError as exc:
        error_message = exc.stderr[:2000] if exc.stderr else str(exc)
        raise self.retry(
            exc=Exception(f"FFmpeg thumbnail generation failed: {error_message}"),
            countdown=10,
        ) from exc
    except Exception as exc:
        raise self.retry(exc=exc, countdown=10) from exc
    finally:
        _remove_file_safely(thumb_path)


@shared_task(bind=True, max_retries=2, rate_limit="4/m")
def generate_video_preview_mp4(self, file_id: str):
    file_obj = _get_file(file_id)
    if not file_obj or not _is_video(file_obj):
        return

    if not file_obj.minio_path:
        _set_preview_failed(file_id)
        return

    source_path = _create_temp_file(".video")
    preview_path = _create_temp_file(".mp4")
    timeout = None

    _set_preview_processing(file_id)

    try:
        _download_from_minio(file_obj.minio_path, source_path)

        probe = _probe_media(source_path)
        video_stream = _get_video_stream(probe)
        if not video_stream:
            raise ValueError("Video stream not found")

        source_width, source_height = _get_video_dimensions(video_stream)

        if not _should_generate_video_preview(file_obj.mime_type or "", source_height):
            _set_preview_completed(
                file_id=file_id,
                preview_path=file_obj.minio_path,
                preview_mime_type=file_obj.mime_type,
                preview_type="video",
                preview_meta={
                    "source": "original",
                    "source_width": source_width,
                    "source_height": source_height,
                },
            )
            return

        target_height = _get_video_preview_height(source_height)
        scale_filter = _build_video_scale_filter(target_height)
        has_audio = _has_audio_stream(probe)

        cmd = _build_ffmpeg_video_preview_command(
            source_path=source_path,
            preview_path=preview_path,
            scale_filter=scale_filter,
            has_audio=has_audio,
        )

        duration = _get_video_duration(probe)

        timeout = max(600, int(duration * 4))
        timeout = min(timeout, 12 * 60 * 60)

        _run_subprocess(cmd, timeout=timeout)

        preview_minio_path = _upload_video_preview_to_minio(file_obj, preview_path)
        _set_preview_completed(
            file_id=file_id,
            preview_path=preview_minio_path,
            preview_mime_type=VIDEO_PREVIEW_MIME_TYPE,
            preview_type="video",
            preview_meta={
                "source": "generated",
                "format": "mp4",
                "source_width": source_width,
                "source_height": source_height,
                "preview_height": target_height,
            },
        )
    except subprocess.TimeoutExpired as exc:
        _set_preview_failed(file_id)
        logger.exception(
            "FFmpeg MP4 preview generation timed out for file_id=%s after %s seconds",
            file_id,
            timeout,
        )
        raise self.retry(
            exc=Exception(
                f"FFmpeg MP4 preview generation timed out after {timeout} seconds"
            ),
            countdown=10,
        ) from exc
    except Exception as exc:
        _set_preview_failed(file_id)
        raise self.retry(exc=exc, countdown=10) from exc
    finally:
        _remove_file_safely(source_path)
        _remove_file_safely(preview_path)


@shared_task(bind=True, max_retries=2)
def extract_media_captured_at(self, file_id: str):
    file_obj = _get_file(file_id)
    if not file_obj:
        return

    if not (_is_image(file_obj) or _is_video(file_obj)):
        return

    if not file_obj.minio_path:
        return

    suffix = ".img" if _is_image(file_obj) else ".video"
    source_path = _create_temp_file(suffix)

    try:
        _download_from_minio(file_obj.minio_path, source_path)

        if _is_image(file_obj):
            captured_at = _extract_image_captured_at(source_path)
        else:
            probe = _probe_media(source_path)
            captured_at = _extract_video_captured_at_from_probe(probe)

        _update_captured_at(file_id, captured_at)

    except Exception as exc:
        logger.exception(
            "Failed to extract captured_at for file_id=%s: %s",
            file_id,
            exc,
        )
        raise self.retry(exc=exc, countdown=10) from exc
    finally:
        _remove_file_safely(source_path)
