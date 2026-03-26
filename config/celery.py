import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("config")

app.config_from_object("django.conf:settings", namespace="CELERY")

app.autodiscover_tasks()

app.conf.task_routes = {
    "apps.content.api.v1.tasks.generate_video_preview_mp4": {"queue": "heavy"},
    "apps.content.api.v1.tasks.generate_video_thumbnail": {"queue": "heavy"},
    "apps.content.api.v1.tasks.generate_image_preview": {"queue": "light"},
    "apps.content.api.v1.tasks.generate_image_thumbnail": {"queue": "light"},
    "apps.content.api.v1.tasks.extract_media_captured_at": {"queue": "light"},
}
