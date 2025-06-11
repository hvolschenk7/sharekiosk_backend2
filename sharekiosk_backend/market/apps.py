from django.apps import AppConfig


class MarketConfig(AppConfig):

    name = "sharekiosk_backend.market"
    verbose_name = "Market Data"

    def ready(self):
        # Import signals module so that receiver decorator can be registered.
        import sharekiosk_backend.market.signals  # noqa
