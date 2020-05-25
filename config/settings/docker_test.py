from .test import *

DATABASES = {
    "default": {
        "NAME": "sharekiosk_backend",
        "USER": "postgres",
        "PASSWORD": "a4pWfmxrDBHkj/IQKixzpjZNUH1KePsTlHpdD1ODw2k=",
        "HOST": "postgres",
        "PORT": "5432",
        "ATOMIC_REQUESTS": True,
        "DISABLE_SERVER_SIDE_CURSORS": True,
        "ENGINE": "django_tenants.postgresql_backend",
    }
}
