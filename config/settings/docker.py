import redis

from .local import *

DATABASES = {
    "default": {
        "NAME": "sharekiosk_backend",
        "USER": "postgres",
        "PASSWORD": "a4pWfmxrDBHkj/IQKixzpjZNUH1KePsTlHpdD1ODw2k=",
        "HOST": "pgbouncer",
        "PORT": "5432",
        "ATOMIC_REQUESTS": True,
        "DISABLE_SERVER_SIDE_CURSORS": True,
        "ENGINE": "django_tenants.postgresql_backend"
    }
}

CACHALOT_ENABLED = False

# https://docs.djangoproject.com/en/dev/ref/settings/#email-host
EMAIL_HOST = "mailhog"
# https://docs.djangoproject.com/en/dev/ref/settings/#email-port
EMAIL_PORT = 1025