from django.apps import AppConfig


class ContentConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.content'

    def ready(self):
        from pillow_heif import register_heif_opener
        register_heif_opener()
        import apps.content.signals.files
