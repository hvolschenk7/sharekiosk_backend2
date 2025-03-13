import logging

import sentry_sdk
from sentry_dramatiq import DramatiqIntegration
from sentry_sdk.integrations.django import DjangoIntegration
from sentry_sdk.integrations.logging import LoggingIntegration
from sentry_sdk.integrations.redis import RedisIntegration

from .base import *  # noqa

# GENERAL
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#secret-key
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY")
# https://docs.djangoproject.com/en/dev/ref/settings/#allowed-hosts
ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv("DJANGO_ALLOWED_HOSTS", "atrade-stage-pub.atrade.vtnx.net").split(
        ","
    )
]

# SECURITY
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#secure-proxy-ssl-header
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
# https://docs.djangoproject.com/en/dev/ref/settings/#secure-ssl-redirect
SECURE_SSL_REDIRECT = bool(strtobool(os.getenv("DJANGO_SECURE_SSL_REDIRECT", "True")))
# https://docs.djangoproject.com/en/dev/ref/settings/#session-cookie-secure
SESSION_COOKIE_SECURE = True
# https://docs.djangoproject.com/en/dev/ref/settings/#csrf-cookie-secure
CSRF_COOKIE_SECURE = True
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

# https://docs.djangoproject.com/en/dev/ref/settings/#csrf-trusted-origins
CSRF_TRUSTED_ORIGINS = ["http://localhost", "http://0.0.0.0", "http://127.0.0.1", "https://*.backend.atrade.co.za"]

# STATIC
# ------------------------------------------------------------------------------
REWRITE_STATIC_URLS = True

# MEDIA
# ------------------------------------------------------------------------------
# https://github.com/moggers87/django-sendfile2
SENDFILE_BACKEND = "django_sendfile.backends.nginx"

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
    "DJANGO_DEFAULT_FROM_EMAIL", "A Trade Backend <general@atrade.co.za>"
)
# https://docs.djangoproject.com/en/dev/ref/settings/#server-email
SERVER_EMAIL = os.getenv("DJANGO_SERVER_EMAIL", DEFAULT_FROM_EMAIL)
# https://docs.djangoproject.com/en/dev/ref/settings/#email-subject-prefix
EMAIL_SUBJECT_PREFIX = os.getenv(
    "DJANGO_EMAIL_SUBJECT_PREFIX", "[A Trade (Staging)]"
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

# Sentry
# ------------------------------------------------------------------------------
SENTRY_DSN = os.getenv("SENTRY_DSN")
SENTRY_LOG_LEVEL = int(os.getenv("DJANGO_SENTRY_LOG_LEVEL", logging.INFO))

sentry_logging = LoggingIntegration(
    level=logging.INFO,  # Capture info and above as breadcrumbs
    event_level=logging.ERROR,  # Send errors as events
)


def mute_rate_limit_exceeded(event, hint):
    try:
        (exception,) = event["exception"]["values"]
        if exception["type"] == "RateLimitExceeded":
            return None
    except KeyError:
        try:
            log_record = hint["log_record"]
            if log_record.msg.startswith("Rate limit exceeded in message"):
                return None
        except KeyError:
            # Not an exception or log record - ignore
            pass

    return event


sentry_sdk.init(
    dsn=SENTRY_DSN,
    integrations=[
        sentry_logging,
        DjangoIntegration(),
        RedisIntegration(),
        DramatiqIntegration(),
    ],
    environment="staging",
    send_default_pii=True,
    before_send=mute_rate_limit_exceeded,
)

LOGGING["disable_existing_loggers"] = True
LOGGING["loggers"]["django.db.backends"] = {"level": "ERROR"}

LOGGING["loggers"]["django.security.DisallowedHost"] = {
    "level": "ERROR",
    "handlers": ["console"],
    "propagate": False,
}

# Errors logged by the SDK itself
LOGGING["loggers"]["sentry_sdk"] = {"level": "ERROR"}

# Your stuff...
# ------------------------------------------------------------------------------

# TODO: revert to official URL after go-live (without 'new' prefix).
STATIC_URL_PREFIX = "https://atrade-stage-pub.atrade.vtnx.net"  # Used to generate static URLs for images in system-generated HTML emails

STATIC_URL_PREFIX_TRADING = "https://test.platform.atrade.co.za"  # Used to generate static URLs for images in system-generated HTML emails

CLIENT_EMAIL = os.getenv('CLIENT_EMAIL')
