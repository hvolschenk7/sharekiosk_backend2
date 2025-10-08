from django.apps import AppConfig


class ClientsAppConfig(AppConfig):

    name = "sharekiosk_backend.clients"
    verbose_name = "Clients"

    def ready(self):
        # Import signals module so that receiver decorator can be registered.
        import sharekiosk_backend.clients.signals  # noqa
