from .staging import *  # noqa

# GENERAL
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#allowed-hosts
ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv("DJANGO_ALLOWED_HOSTS", "backend.atrade.co.za").split(",")
]

# SECURITY
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#csrf-trusted-origins
CSRF_TRUSTED_ORIGINS = [
    "localhost",
    "0.0.0.0",
    "127.0.0.1",
    "156.38.193.98",
    "backend.atrade.co.za",
]

# EMAIL
# ------------------------------------------------------------------------------
# https://docs.djangoproject.com/en/dev/ref/settings/#email-subject-prefix
EMAIL_SUBJECT_PREFIX = os.getenv("DJANGO_EMAIL_SUBJECT_PREFIX", "[A Trade]")

# This setting can be used to prevent clients from receiving unintended emails from pre-production systems.
# Valid config values are:
#   1. 'staff': only send email if a user with the same email address exists with the `is_staff` check enabled
#   2. 'all': deliver emails to any valid email address, including ALL client accounts
EMAIL_ALLOWLIST = os.getenv("EMAIL_ALLOWLIST", "all")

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

# Clickatell SMS integration
# This setting can be used to prevent clients from receiving unintended text messages from pre-production systems.
# Valid config values are:
#   1. 'staff': only send messages if a user with the same cell phone number exists with the `is_staff` check enabled
#   2. 'all': deliver messages to any phone number, including ALL client accounts
CLICKATELL_ALLOWLIST = os.getenv("CLICKATELL_ALLOWLIST", "all")

# Sentry
# ------------------------------------------------------------------------------
sentry_sdk.init(
    dsn=SENTRY_DSN,
    integrations=[
        sentry_logging,
        DjangoIntegration(),
        RedisIntegration(),
        DramatiqIntegration(),
    ],
    environment="production",
    send_default_pii=True,
    before_send=mute_rate_limit_exceeded,
)

# Your stuff...
# ------------------------------------------------------------------------------
STATIC_URL_PREFIX = "http://backend.atrade.co.za"  # Used to generate static URLs for images in system-generated HTML emails

STATIC_URL_PREFIX_TRADING = "https://platform.atrade.co.za/"  # Used to generate static URLs for images in system-generated HTML emails
