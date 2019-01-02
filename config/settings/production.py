from .staging import *  # noqa

# GENERAL
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#allowed-hosts
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["backend.atrade.co.za"])

# SECURITY
# ------------------------------------------------------------------------------
CSRF_TRUSTED_ORIGINS = [
    "localhost",
    "0.0.0.0",
    "127.0.0.1",
    "156.38.141.26",
    "backend.atrade.co.za",
]

# https://docs.sentry.io/clients/python/advanced/#client-arguments
RAVEN_CONFIG = {
    "dsn": SENTRY_DSN,
    "environment": "production"
}
# Your stuff...
# ------------------------------------------------------------------------------
ZANIBAL_DATA_SCRAMBLE = False
