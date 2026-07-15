from django.apps import AppConfig


class CoreConfig(AppConfig):
    name = 'core'
    verbose_name = 'Portal Interno'

    def ready(self):
        from . import signals  # noqa: F401  (registra os receivers)
