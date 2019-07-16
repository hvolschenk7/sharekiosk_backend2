import os

from django.apps import AppConfig
from django.conf import settings
from dramatiq import get_broker

if not settings.configured:
    # set the default Django settings module for the 'dramatiq' program.
    os.environ.setdefault(
        "DJANGO_SETTINGS_MODULE", "config.settings.local"
    )  # pragma: no cover


class DramatiqAppConfig(AppConfig):
    name = "sharekiosk_backend.taskapp"
    verbose_name = "dramatiq Config"

    def ready(self):

        if hasattr(settings, "RAVEN_CONFIG"):
            # Since raven is required in production only,
            # imports might (most surely will) be wiped out
            # during PyCharm code clean up started
            # in other environments.
            # @formatter:off
            from raven import Client as RavenClient
            from .middleware import SentryMiddleware

            # @formatter:on

            raven_client = RavenClient(
                dsn=settings.RAVEN_CONFIG["dsn"],
                environment=settings.RAVEN_CONFIG["environment"],
            )
            get_broker().add_middleware(SentryMiddleware(raven_client))
