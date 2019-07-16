import logging

from .base import *  # noqa

# GENERAL
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#secret-key
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY")
# https://docs.djangoproject.com/en/dev/ref/settings/#allowed-hosts
ALLOWED_HOSTS = list(os.getenv("DJANGO_ALLOWED_HOSTS", ["test.backend.atrade.co.za"]))

# SECURITY
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#secure-proxy-ssl-header
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
# https://docs.djangoproject.com/en/dev/ref/settings/#secure-ssl-redirect
SECURE_SSL_REDIRECT = bool(strtobool(os.getenv("DJANGO_SECURE_SSL_REDIRECT", "True")))
# https://docs.djangoproject.com/en/dev/ref/settings/#session-cookie-secure
SESSION_COOKIE_SECURE = True
# https://docs.djangoproject.com/en/dev/ref/settings/#session-cookie-httponly
SESSION_COOKIE_HTTPONLY = True
# https://docs.djangoproject.com/en/dev/ref/settings/#csrf-cookie-secure
CSRF_COOKIE_SECURE = True
# https://docs.djangoproject.com/en/dev/ref/settings/#csrf-cookie-httponly
CSRF_COOKIE_HTTPONLY = False
# https://docs.djangoproject.com/en/dev/topics/security/#ssl-https
# https://docs.djangoproject.com/en/dev/ref/settings/#secure-hsts-seconds
# TODO: set this to 60 seconds first and then to 518400 once you prove the former works
SECURE_HSTS_SECONDS = 518_400
# https://docs.djangoproject.com/en/dev/ref/settings/#secure-hsts-include-subdomains
SECURE_HSTS_INCLUDE_SUBDOMAINS = bool(
    strtobool(os.getenv("DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS", "True"))
)

# https://docs.djangoproject.com/en/dev/ref/settings/#secure-hsts-preload
SECURE_HSTS_PRELOAD = bool(strtobool(os.getenv("DJANGO_SECURE_HSTS_PRELOAD", "True")))
# https://docs.djangoproject.com/en/dev/ref/middleware/#x-content-type-options-nosniff
SECURE_CONTENT_TYPE_NOSNIFF = bool(
    strtobool(os.getenv("DJANGO_SECURE_CONTENT_TYPE_NOSNIFF", "True"))
)

# https://docs.djangoproject.com/en/dev/ref/settings/#secure-browser-xss-filter
SECURE_BROWSER_XSS_FILTER = True
# https://docs.djangoproject.com/en/dev/ref/settings/#x-frame-options
X_FRAME_OPTIONS = "DENY"

# https://docs.djangoproject.com/en/dev/ref/settings/#csrf-trusted-origins
CSRF_TRUSTED_ORIGINS = ["localhost", "0.0.0.0", "127.0.0.1", "*.backend.atrade.co.za"]

# STATIC
# ------------------------------------------------------------------------------
REWRITE_STATIC_URLS = True

# TEMPLATES
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#templates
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
# https://docs.djangoproject.com/en/dev/ref/settings/#default-from-email
DEFAULT_FROM_EMAIL = os.getenv(
    "DJANGO_DEFAULT_FROM_EMAIL", "ShareKiosk Backend <general@atrade.co.za>"
)
# https://docs.djangoproject.com/en/dev/ref/settings/#server-email
SERVER_EMAIL = os.getenv("DJANGO_SERVER_EMAIL", DEFAULT_FROM_EMAIL)
# https://docs.djangoproject.com/en/dev/ref/settings/#email-subject-prefix
EMAIL_SUBJECT_PREFIX = os.getenv(
    "DJANGO_EMAIL_SUBJECT_PREFIX", "[ShareKiosk Backend (Staging)]"
)

EMAIL_HOST = os.getenv("EMAIL_HOST")
EMAIL_PORT = os.getenv("EMAIL_PORT")
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD")
EMAIL_USE_TLS = os.getenv("EMAIL_USE_TLS")

# Gunicorn
# ------------------------------------------------------------------------------
INSTALLED_APPS += ["gunicorn"]  # noqa F405

# django-compressor
# ------------------------------------------------------------------------------
# https://django-compressor.readthedocs.io/en/latest/settings/#django.conf.settings.COMPRESS_ENABLED
COMPRESS_ENABLED = bool(strtobool(os.getenv("COMPRESS_ENABLED", "True")))

# raven
# ------------------------------------------------------------------------------
# https://docs.sentry.io/clients/python/integrations/django/
INSTALLED_APPS += ["raven.contrib.django.raven_compat"]  # noqa F405
MIDDLEWARE = [
    # https://docs.sentry.io/clients/python/integrations/django/#message-references
    "raven.contrib.django.raven_compat.middleware.SentryResponseErrorIdMiddleware",
    # https://docs.sentry.io/clients/python/integrations/django/#logging
    "raven.contrib.django.raven_compat.middleware.Sentry404CatchMiddleware",
] + MIDDLEWARE

# Sentry
# ------------------------------------------------------------------------------
SENTRY_DSN = os.getenv("SENTRY_DSN")
SENTRY_CLIENT = os.getenv(
    "DJANGO_SENTRY_CLIENT", "raven.contrib.django.raven_compat.DjangoClient"
)

LOGGING = {
    "version": 1,
    "disable_existing_loggers": True,
    "filters": {"tenant_context": {"()": "django_tenants.log.TenantContextFilter"}},
    "root": {"level": "WARNING", "handlers": ["sentry"]},
    "formatters": {
        "verbose": {
            "format": "%(levelname)s %(asctime)s %(module)s "
            "%(process)d %(thread)d %(message)s"
        },
        "basic": {"format": "[%(asctime)s] %(levelname)s: %(message)s"},
        "csv": {"format": "[%(asctime)s], %(levelname)8s, %(message)s"},
        "tenant_context": {
            "format": "[%(schema_name)s:%(domain_url)s] %(levelname)-7s %(asctime)s %(message)s"
        },
    },
    "handlers": {
        "sentry": {
            "level": "ERROR",
            "class": "raven.contrib.django.raven_compat.handlers.SentryHandler",
        },
        "console": {
            # "filters": ["tenant_context"],
            "level": "DEBUG",
            "class": "logging.StreamHandler",
            "formatter": "basic",
        },
        "redis": {
            "level": "INFO",
            "class": "sharekiosk_backend.core.logging.redis.RedisHandler",
            "redis": redis.Redis.from_url(REDIS_URL),
            "formatter": "verbose",
        },
        "csv_file": {
            "level": "DEBUG",
            "class": "logging.FileHandler",
            "formatter": "csv",
            "filename": f"{ROOT_DIR}/django.csv",
        },
    },
    "loggers": {
        "django.db.backends": {
            "level": "ERROR",
            "handlers": ["console"],
            "propagate": False,
        },
        "raven": {"level": "DEBUG", "handlers": ["console"], "propagate": False},
        "sentry.errors": {
            "level": "DEBUG",
            "handlers": ["console"],
            "propagate": False,
        },
        "django.security.DisallowedHost": {
            "level": "ERROR",
            "handlers": ["console", "sentry"],
            "propagate": False,
        },
        "sharekiosk_backend": {"handlers": ["console", "sentry"], "level": "DEBUG"},
        REDIS_LOGGER: {"handlers": ["redis", "console", "csv_file"], "level": "INFO"},
        "wtfix": {"handlers": ["console", "sentry"], "level": "DEBUG"},
    },
}

# https://docs.sentry.io/clients/python/advanced/#client-arguments
RAVEN_CONFIG = {"dsn": SENTRY_DSN, "environment": "staging"}
# Your stuff...
# ------------------------------------------------------------------------------
ZANIBAL_DATA_SCRAMBLE = bool(strtobool(os.getenv("ZANIBAL_DATA_SCRAMBLE", "True")))

STATIC_URL_PREFIX = (
    "http://test.backend.atrade.co.za"
)  # Used to generate static URLs for images in system-generated HTML emails
