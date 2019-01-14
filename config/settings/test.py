"""
With these settings, tests run faster.
"""
from django_tenants.test.cases import TenantTestCase

from .base import *  # noqa
from .base import env

# GENERAL
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#debug
DEBUG = False
# https://docs.djangoproject.com/en/dev/ref/settings/#secret-key
SECRET_KEY = env(
    "DJANGO_SECRET_KEY",
    default="6LMjSvdeHBaekYPWko8CtaRT3qeVMIDe9oIUNI0qDUr72yT8Rn7bDIEUbn8KbcVD",
)
# https://docs.djangoproject.com/en/dev/ref/settings/#test-runner
TEST_RUNNER = "django.test.runner.DiscoverRunner"

# DATABASES
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#databases
# Don't use pgbouncer connection pool for test database
DATABASES = {"default": env.db("DATABASE_URL", default="postgres:///atrade_backend")}
DATABASES["default"]["ATOMIC_REQUESTS"] = True
# https://django-tenants.readthedocs.io/en/latest/install.html#basin c-settings
DATABASES["default"]["ENGINE"] = "django_tenants.postgresql_backend"

DATABASES["default"]["CONN_MAX_AGE"] = env.int(
    "CONN_MAX_AGE", default=None
)  # noqa F405

# CACHES
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#caches
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        "LOCATION": "",
    }
}

# PASSWORDS
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#password-hashers
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

# TEMPLATES
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#templates
TEMPLATES[0]["OPTIONS"]["debug"] = DEBUG  # noqa F405
TEMPLATES[0]["OPTIONS"]["loaders"] = [  # noqa F405
    (
        "django_tenants.template.loaders.cached.Loader",
        [
            "django_tenants.template.loaders.filesystem.Loader",
            "django.template.loaders.filesystem.Loader",
            "django.template.loaders.app_directories.Loader",
        ],
    )
]

# EMAIL
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#email-backend
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
# https://docs.djangoproject.com/en/dev/ref/settings/#email-host
EMAIL_HOST = "localhost"
# https://docs.djangoproject.com/en/dev/ref/settings/#email-port
EMAIL_PORT = 1025

# Your stuff...
# ------------------------------------------------------------------------------
ZANIBAL_DATA_SCRAMBLE = False

# https://github.com/Bogdanp/django_dramatiq#testing
DRAMATIQ_BROKER = {
    "BROKER": "dramatiq.brokers.stub.StubBroker",
    "OPTIONS": {},
    "MIDDLEWARE": [
        "atrade_backend.taskapp.middleware.LoggingMiddleware",
        "dramatiq.middleware.AgeLimit",
        "dramatiq.middleware.TimeLimit",
        "dramatiq.middleware.Retries",
        # "dramatiq.middleware.Callbacks",
        # "dramatiq.middleware.Pipelines",
        # "django_dramatiq.middleware.AdminMiddleware",  # Enabling this causes tests to hang for some reason.
        "django_dramatiq.middleware.DbConnectionsMiddleware",
    ]
}

# https://django-tenants.readthedocs.io/en/latest/static.html#static-files-finders-aware-tenant
CURRENT_SCHEMA_TO_SERVER_STATICFILES = TenantTestCase.get_test_schema_name()  # Needed to serve static files locally in multi-tenant setup.
