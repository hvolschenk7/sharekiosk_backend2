from django.apps import AppConfig


class RegistryAppConfig(AppConfig):

    name = "sharekiosk_backend.registry"
    verbose_name = "Registry"

    def ready(self):
        """
        Register all registry-related signals.
        """
        # Update registry whenever a client is saved.
        # TODO: Might miss changes that are made via django-admin on related ForeignKey models.
        try:
            import sharekiosk_backend.registry.signals  # noqa F401
        except ImportError:
            pass
