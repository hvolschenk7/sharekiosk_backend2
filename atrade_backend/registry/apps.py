from django.apps import AppConfig
from django.db.models.signals import post_save


class RegistryAppConfig(AppConfig):

    name = "atrade_backend.registry"
    verbose_name = "Registry"

    def ready(self):
        """
        Register all registry-related signals.
        """
        from .signals import update_registry_client_record
        from atrade_backend.clients.models import Client

        # Update registry whenever a client is saved.
        # TODO: Might miss changes that are made via django-admin on related ForeignKey models.
        post_save.connect(update_registry_client_record, sender=Client)
