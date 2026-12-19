from django.apps import AppConfig


class SignaturesConfig(AppConfig):
    default_auto_field = "django.db.models.AutoField"
    name = "apps.signatures"
    verbose_name = "Velldot Signatures & Digital Cards"

    def ready(self):
        from apps.signatures import signals  # noqa: F401
