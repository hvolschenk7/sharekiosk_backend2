from .staging import *  # noqa

# GENERAL
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#allowed-hosts
ALLOWED_HOSTS = list(os.getenv("DJANGO_ALLOWED_HOSTS", ["backend.atrade.co.za"]))

# SECURITY
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#csrf-trusted-origins
CSRF_TRUSTED_ORIGINS = [
    "localhost",
    "0.0.0.0",
    "127.0.0.1",
    "156.38.141.26",
    "backend.atrade.co.za",
]

# EMAIL
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#email-backend
# TODO: Enable email sending in production as part of cut-over procedures.
EMAIL_BACKEND = os.getenv(
    "DJANGO_EMAIL_BACKEND", "django.core.mail.backends.dummy.EmailBackend"
)

# django-rest-framework
# ------------------------------------------------------------------------------
# https://www.django-rest-framework.org/api-guide/throttling/#setting-the-throttling-policy
REST_FRAMEWORK["DEFAULT_THROTTLE_CLASSES"] = (
    "rest_framework.throttling.AnonRateThrottle",
    "rest_framework.throttling.UserRateThrottle",
)
REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"] = {
    "anon": "100000/day",
    "user": "10000/day",
}  # Set throttles to avoid API abuse

# https://docs.sentry.io/clients/python/advanced/#client-arguments
RAVEN_CONFIG = {"dsn": SENTRY_DSN, "environment": "production"}
# Your stuff...
# ------------------------------------------------------------------------------
ZANIBAL_DATA_SCRAMBLE = bool(strtobool(os.getenv("ZANIBAL_DATA_SCRAMBLE", "False")))

STATIC_URL_PREFIX = (
    "http://backend.atrade.co.za"
)  # Used to generate static URLs for images in system-generated HTML emails
