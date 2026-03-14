import contextlib
import json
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

IMAGE_PREVIEW_MAX_SIZE = (2560, 2560)
IMAGE_PREVIEW_QUALITY = 88
IMAGE_PREVIEW_CONTENT_TYPE = "image/webp"

VIDEO_PREVIEW_MAX_HEIGHT = 1080
VIDEO_PREVIEW_MIME_TYPE = "video/mp4"

BROWSER_SUPPORTED_VIDEO_MIME_TYPES = {
    "video/mp4",
    "video/webm",
    "video/ogg",
}

Image.MAX_IMAGE_PIXELS = 500_000_000


def _build_thumbnail_path(file_obj: File) -> str:
    if (file_obj.mime_type or "").startswith("video/"):
        return f"thumbnails/videos/{file_obj.id}.jpg"
    return f"thumbnails/images/{file_obj.id}.jpg"


def _build_image_preview_path(file_obj: File) -> str:
    return f"previews/images/{file_obj.id}.webp"


def _build_video_preview_path(file_obj: File) -> str:
    return f"previews/videos/{file_obj.id}.mp4"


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


def _upload_image_preview_to_minio(file_obj: File, preview_path: str) -> str:
    preview_minio_path = _build_image_preview_path(file_obj)

    minio_client.fput_object(
        bucket_name=settings.MINIO_BUCKET,
        object_name=preview_minio_path,
        file_path=preview_path,
        content_type=IMAGE_PREVIEW_CONTENT_TYPE,
    )

    return preview_minio_path


def _upload_video_preview_to_minio(file_obj: File, preview_path: str) -> str:
    preview_minio_path = _build_video_preview_path(file_obj)

    minio_client.fput_object(
        bucket_name=settings.MINIO_BUCKET,
        object_name=preview_minio_path,
        file_path=preview_path,
        content_type=VIDEO_PREVIEW_MIME_TYPE,
    )

    return preview_minio_path


def _update_thumbnail_path(file_id: str, thumbnail_minio_path: str) -> None:
    File.objects.filter(id=file_id).update(
        thumbnail_path=thumbnail_minio_path,
    )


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
            if "transparency" in img.info:
                img = img.convert("RGBA")
            else:
                img = img.convert("RGB")

        img.thumbnail(IMAGE_PREVIEW_MAX_SIZE, Image.Resampling.LANCZOS)

        img.save(
            output_path,
            format="WEBP",
            quality=IMAGE_PREVIEW_QUALITY,
            method=6,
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


def _get_video_preview_height(source_height: int) -> int:
    return min(source_height, VIDEO_PREVIEW_MAX_HEIGHT)


def _build_video_scale_filter(target_height: int) -> str:
    return f"scale=-2:{target_height}:force_original_aspect_ratio=decrease,format=yuv420p"


def _should_generate_video_preview(mime_type: str, source_height: int) -> bool:
    if mime_type not in BROWSER_SUPPORTED_VIDEO_MIME_TYPES:
        return True

    if source_height > VIDEO_PREVIEW_MAX_HEIGHT:
        return True

    return False


@shared_task(bind=True, max_retries=3)
def generate_image_thumbnail(self, file_id: str):
    file_obj = File.objects.filter(id=file_id).first()
    if not file_obj:
        return

    if not (file_obj.mime_type or "").startswith("image/"):
        return

    if not file_obj.minio_path:
        return

    source_path = None
    thumb_path = None

    try:
        with tempfile.NamedTemporaryFile(suffix=".img", delete=False) as tmp_source:
            source_path = tmp_source.name

        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp_thumb:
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
            exc=Exception(f"Unsupported or broken image file: {e}"),
            countdown=10,
        ) from e
    except Exception as e:
        raise self.retry(exc=e, countdown=10) from e
    finally:
        _remove_file_safely(source_path)
        _remove_file_safely(thumb_path)


@shared_task(bind=True, max_retries=3)
def generate_image_preview(self, file_id: str):
    file_obj = File.objects.filter(id=file_id).first()
    if not file_obj:
        return

    mime_type = file_obj.mime_type or ""
    if not mime_type.startswith("image/"):
        return

    if not file_obj.minio_path:
        _set_preview_failed(file_id)
        return

    source_path = None
    preview_path = None

    try:
        _set_preview_processing(file_id)

        with tempfile.NamedTemporaryFile(suffix=".img", delete=False) as tmp_source:
            source_path = tmp_source.name

        with tempfile.NamedTemporaryFile(suffix=".webp", delete=False) as tmp_preview:
            preview_path = tmp_preview.name

        minio_client.fget_object(
            bucket_name=settings.MINIO_BUCKET,
            object_name=file_obj.minio_path,
            file_path=source_path,
        )

        _process_image_to_preview_webp(
            source_path=source_path,
            output_path=preview_path,
        )

        preview_minio_path = _upload_image_preview_to_minio(
            file_obj=file_obj,
            preview_path=preview_path,
        )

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

    except UnidentifiedImageError as e:
        _set_preview_failed(file_id)
        raise self.retry(
            exc=Exception(f"Unsupported or broken image file: {e}"),
            countdown=10,
        ) from e
    except Exception as e:
        _set_preview_failed(file_id)
        raise self.retry(exc=e, countdown=10) from e
    finally:
        _remove_file_safely(source_path)
        _remove_file_safely(preview_path)


@shared_task(bind=True, max_retries=3)
def generate_video_thumbnail(self, file_id: str):
    file_obj = File.objects.filter(id=file_id).first()
    if not file_obj:
        return

    if not file_obj.mime_type or not file_obj.mime_type.startswith("video/"):
        return

    if not file_obj.minio_path:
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
        raise self.retry(exc=e, countdown=10) from e
    finally:
        _remove_file_safely(thumb_path)


@shared_task(bind=True, max_retries=2)
def generate_video_preview_mp4(self, file_id: str):
    file_obj = File.objects.filter(id=file_id).first()
    if not file_obj:
        return

    mime_type = file_obj.mime_type or ""
    if not mime_type.startswith("video/"):
        return

    if not file_obj.minio_path:
        _set_preview_failed(file_id)
        return

    source_path = None
    preview_path = None

    try:
        _set_preview_processing(file_id)

        with tempfile.NamedTemporaryFile(suffix=".video", delete=False) as tmp_source:
            source_path = tmp_source.name

        minio_client.fget_object(
            bucket_name=settings.MINIO_BUCKET,
            object_name=file_obj.minio_path,
            file_path=source_path,
        )

        probe = _probe_media(source_path)
        video_stream = _get_video_stream(probe)

        if not video_stream:
            raise Exception("Video stream not found")

        source_width = int(video_stream.get("width") or 0)
        source_height = int(video_stream.get("height") or 0)

        if not source_width or not source_height:
            raise Exception("Invalid source resolution")

        if not _should_generate_video_preview(
            mime_type=mime_type,
            source_height=source_height,
        ):
            _set_preview_completed(
                file_id=file_id,
                preview_path=file_obj.minio_path,
                preview_mime_type=mime_type,
                preview_type="video",
                preview_meta={
                    "source": "original",
                    "source_width": source_width,
                    "source_height": source_height,
                },
            )
            return

        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp_preview:
            preview_path = tmp_preview.name

        target_height = _get_video_preview_height(source_height)
        scale_filter = _build_video_scale_filter(target_height)

        has_audio = any(
            stream.get("codec_type") == "audio"
            for stream in probe.get("streams", [])
        )

        cmd = [
            "ffmpeg",
            "-y",
            "-i",
            source_path,
            "-movflags",
            "+faststart",
            "-vf",
            scale_filter,
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-crf",
            "30",
            "-pix_fmt",
            "yuv420p",
        ]

        if has_audio:
            cmd.extend(
                [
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

        subprocess.run(
            cmd,
            check=True,
            capture_output=True,
            text=True,
        )

        preview_minio_path = _upload_video_preview_to_minio(
            file_obj=file_obj,
            preview_path=preview_path,
        )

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

    except subprocess.CalledProcessError as e:
        _set_preview_failed(file_id)
        error_message = e.stderr[:4000] if e.stderr else str(e)
        print("FFMPEG COMMAND:", " ".join(cmd))
        print("FFMPEG STDERR:", error_message)
        raise self.retry(
            exc=Exception(f"FFmpeg MP4 preview generation failed: {error_message}"),
            countdown=10,
        ) from e
    except Exception as e:
        _set_preview_failed(file_id)
        raise self.retry(exc=e, countdown=10) from e
    finally:
        _remove_file_safely(source_path)
        _remove_file_safely(preview_path)