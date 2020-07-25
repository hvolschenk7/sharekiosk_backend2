import sentry_sdk
from sentry_dramatiq import DramatiqIntegration
from sentry_sdk.integrations.logging import LoggingIntegration
from sentry_sdk.integrations.redis import RedisIntegration

from .base import *  # noqa

# Sentry
# ------------------------------------------------------------------------------
SENTRY_DSN = os.getenv("SENTRY_DSN")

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
    integrations=[sentry_logging, RedisIntegration(), DramatiqIntegration()],
    environment="new-staging",
    send_default_pii=True,
    before_send=mute_rate_limit_exceeded,
)
