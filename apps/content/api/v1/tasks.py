import contextlib
import json
import logging
import os
import shutil
import subprocess
import tempfile
from datetime import UTC, datetime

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

QUALITY_PROFILES = [
    {"label": "1080p", "height": 1080, "bitrate": "4000k", "audio": "192k"},
    {"label": "720p", "height": 720, "bitrate": "2500k", "audio": "128k"},
    {"label": "480p", "height": 480, "bitrate": "1000k", "audio": "128k"},
    {"label": "360p", "height": 360, "bitrate": "600k", "audio": "96k"},
    {"label": "240p", "height": 240, "bitrate": "300k", "audio": "64k"},
]

VIDEO_PREVIEW_MIME_TYPE = "video/mp4"

EXIF_TAGS = {v: k for k, v in ExifTags.TAGS.items()}

BROWSER_SUPPORTED_VIDEO_MIME_TYPES = {
    "video/mp4",
    "video/webm",
    "video/ogg",
}

Image.MAX_IMAGE_PIXELS = 178_000_000  # ~13,000 x 13,000 — safe limit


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
            method=4,  # was 6 — method=4 is much faster with negligible quality loss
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


def _has_audio_stream(probe: dict) -> bool:
    return any(
        stream.get("codec_type") == "audio" for stream in probe.get("streams", [])
    )


def _should_generate_video_preview(mime_type: str, source_height: int) -> bool:
    return mime_type not in BROWSER_SUPPORTED_VIDEO_MIME_TYPES or source_height > 240


def _build_ffmpeg_multi_quality_command(
    source_path: str,
    output_dir: str,
    source_height: int,
    has_audio: bool,
) -> tuple[list[str], list[dict]]:
    cmd = [
        "ffmpeg",
        "-y",
        "-nostdin",
        "-hide_banner",
        "-threads",
        "2",
        "-i",
        source_path,
    ]

    active_profiles = [q for q in QUALITY_PROFILES if q["height"] <= source_height]
    if not active_profiles:
        active_profiles = [QUALITY_PROFILES[-1]]

    outputs = []
    for q in active_profiles:
        output_path = os.path.join(output_dir, f"{q['label']}.mp4")
        scale = f"scale=-2:{q['height']}:force_original_aspect_ratio=decrease"

        cmd.extend(
            [
                "-map",
                "0:v:0",
                "-vf",
                f"{scale},fps=24",
                "-c:v",
                "libx264",
                "-preset",
                "fast",
                "-crf",
                "28",
                "-maxrate",
                q["bitrate"],
                "-bufsize",
                str(int(q["bitrate"].replace("k", "")) * 2) + "k",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
            ]
        )

        if has_audio:
            cmd.extend(
                [
                    "-map",
                    "0:a:0?",
                    "-c:a",
                    "aac",
                    "-b:a",
                    q["audio"],
                    "-ac",
                    "2",
                ]
            )
        else:
            cmd.append("-an")

        cmd.append(output_path)
        outputs.append(
            {"label": q["label"], "height": q["height"], "path": output_path}
        )

    return cmd, outputs


def _build_ffmpeg_thumbnail_command(
    source_path: str,
    thumb_path: str,
) -> list[str]:
    return [
        "ffmpeg",
        "-y",
        "-nostdin",
        "-hide_banner",
        "-ss",
        "00:00:01",
        "-i",
        source_path,
        "-vframes",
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


### PIPELINE TASKS — download file ONCE, do all processing, then cleanup


@shared_task(bind=True, max_retries=3)
def process_image_pipeline(self, file_id: str):
    """
    Single pipeline task for images: downloads the file ONCE from MinIO,
    then does all processing (EXIF extraction + thumbnail + preview).
    """
    file_obj = _get_file(file_id)
    if not file_obj or not _is_image(file_obj) or not file_obj.minio_path:
        return

    source_path = _create_temp_file(".img")
    thumb_path = _create_temp_file(".jpg")
    preview_path = _create_temp_file(".webp")

    _set_preview_processing(file_id)

    try:
        # === ONE download from MinIO ===
        _download_from_minio(file_obj.minio_path, source_path)

        # Step 1: Extract EXIF captured_at
        try:
            captured_at = _extract_image_captured_at(source_path)
            _update_captured_at(file_id, captured_at)
        except Exception:
            logger.exception(
                "Failed to extract captured_at for image file_id=%s",
                file_id,
            )

        # Step 2: Generate thumbnail (400x400 JPEG)
        try:
            _process_image_to_400x400_jpeg(source_path, thumb_path)
            thumbnail_minio_path = _upload_thumbnail_to_minio(file_obj, thumb_path)
            _update_thumbnail_path(file_id, thumbnail_minio_path)
        except Exception:
            logger.exception(
                "Failed to generate thumbnail for image file_id=%s",
                file_id,
            )

        # Step 3: Generate preview (WebP)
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
        _remove_file_safely(thumb_path)
        _remove_file_safely(preview_path)


@shared_task(bind=True, max_retries=2, rate_limit="3/m")
def process_video_pipeline(self, file_id: str):
    """
    Single pipeline task for videos: downloads the file ONCE from MinIO,
    then does all processing (metadata + thumbnail + preview transcoding).
    """
    file_obj = _get_file(file_id)
    if not file_obj or not _is_video(file_obj):
        return

    if not file_obj.minio_path:
        _set_preview_failed(file_id)
        return

    source_path = _create_temp_file(".video")
    thumb_path = _create_temp_file(".jpg")
    temp_dir = None
    timeout = None

    _set_preview_processing(file_id)

    try:
        # === ONE download from MinIO ===
        _download_from_minio(file_obj.minio_path, source_path)

        # Step 1: Probe media metadata
        probe = _probe_media(source_path)

        # Step 2: Extract captured_at from metadata
        try:
            captured_at = _extract_video_captured_at_from_probe(probe)
            _update_captured_at(file_id, captured_at)
        except Exception:
            logger.exception(
                "Failed to extract captured_at for video file_id=%s",
                file_id,
            )

        # Step 3: Generate thumbnail from local file (no presigned URL needed)
        try:
            cmd = _build_ffmpeg_thumbnail_command(source_path, thumb_path)
            _run_subprocess(cmd)
            thumbnail_minio_path = _upload_thumbnail_to_minio(file_obj, thumb_path)
            _update_thumbnail_path(file_id, thumbnail_minio_path)
        except Exception:
            logger.exception(
                "Failed to generate thumbnail for video file_id=%s",
                file_id,
            )

        # Step 4: Generate preview (transcode to MP4 if needed)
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

        has_audio = _has_audio_stream(probe)
        temp_dir = tempfile.mkdtemp()

        cmd, outputs = _build_ffmpeg_multi_quality_command(
            source_path=source_path,
            output_dir=temp_dir,
            source_height=source_height,
            has_audio=has_audio,
        )

        duration = _get_video_duration(probe)
        timeout = max(1200, int(duration * 10))
        timeout = min(timeout, 12 * 60 * 60)

        _run_subprocess(cmd, timeout=timeout)

        streams_meta = []
        for out in outputs:
            object_name = f"previews/videos/{file_obj.id}_{out['label']}.mp4"
            _upload_file_to_minio(
                object_name=object_name,
                file_path=out["path"],
                content_type=VIDEO_PREVIEW_MIME_TYPE,
            )
            streams_meta.append(
                {"label": out["label"], "path": object_name, "height": out["height"]}
            )

        highest_quality_path = streams_meta[0]["path"]

        _set_preview_completed(
            file_id=file_id,
            preview_path=highest_quality_path,
            preview_mime_type=VIDEO_PREVIEW_MIME_TYPE,
            preview_type="video",
            preview_meta={
                "source": "generated",
                "format": "multi_mp4",
                "source_width": source_width,
                "source_height": source_height,
                "streams": streams_meta,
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
        _remove_file_safely(thumb_path)
        if temp_dir and os.path.exists(temp_dir):
            shutil.rmtree(temp_dir, ignore_errors=True)
