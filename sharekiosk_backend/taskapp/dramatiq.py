import os

from django.apps import AppConfig
from django.conf import settings

if not settings.configured:
    # set the default Django settings module for the 'dramatiq' program.
    os.environ.setdefault(
        "DJANGO_SETTINGS_MODULE", "config.settings.local"
    )  # pragma: no cover


class DramatiqAppConfig(AppConfig):
    name = "sharekiosk_backend.taskapp"
    verbose_name = "dramatiq Config"
