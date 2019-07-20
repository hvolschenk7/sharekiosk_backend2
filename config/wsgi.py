"""
WSGI config for ShareKiosk Backend project.

This module contains the WSGI application used by Django's development server
and any production WSGI deployments. It should expose a module-level variable
named ``application``. Django's ``runserver`` and ``runfcgi`` commands discover
this application via the ``WSGI_APPLICATION`` setting.

Usually you will have the standard Django WSGI application here, but it also
might make sense to replace the whole Django WSGI application with a custom one
that later delegates to the Django one. For example, you could introduce WSGI
middleware here, or combine a Django application with an application of another
framework.

"""
import os
import sys
from dotenv import load_dotenv
from pathlib import Path  # python3 only

from django.core.wsgi import get_wsgi_application
from django.db.backends.signals import connection_created
from django.dispatch import receiver

# This allows easy placement of apps within the interior
# sharekiosk_backend directory.
app_path = os.path.abspath(
    os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir)
)
sys.path.append(os.path.join(app_path, "sharekiosk_backend"))


ROOT_DIR = Path(__file__).parents[
    1
]  # (sharekiosk_backend/config/wsgi.py - 2 = sharekiosk_backend/)

env_path = Path(ROOT_DIR) / ".env"
load_dotenv(dotenv_path=env_path)

if os.getenv("DJANGO_SETTINGS_MODULE") == (
    "config.settings.production" or "config.settings.staging"
):
    from raven.contrib.django.raven_compat.middleware.wsgi import Sentry
# We defer to a DJANGO_SETTINGS_MODULE already in the environment. This breaks
# if running multiple sites in the same mod_wsgi process. To fix this, use
# mod_wsgi daemon mode with each site in its own daemon process, or use
# os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.production"
# os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.production")

# This application object is used by any WSGI server configured to use this
# file. This includes Django's development server, if the WSGI_APPLICATION
# setting points here.
application = get_wsgi_application()
if os.getenv("DJANGO_SETTINGS_MODULE") == (
    "config.settings.production" or "config.settings.staging"
):
    application = Sentry(application)
# Apply WSGI middleware here.
# from helloworld.wsgi import HelloWorldApplication
# application = HelloWorldApplication(application)


# DB statement timeouts. See: https://medium.com/@hakibenita/9-django-tips-for-working-with-databases-beba787ed7d3
@receiver(connection_created)
def setup_postgres(connection, **kwargs):
    if connection.vendor != "postgresql":
        return

    # Timeout statements after 30 seconds.
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SET statement_timeout TO 30000;
        """
        )
