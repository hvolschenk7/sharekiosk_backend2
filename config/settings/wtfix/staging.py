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
    event_level=None,  # Send no events from log messages
)

sentry_sdk.init(
    dsn=SENTRY_DSN,
    integrations=[sentry_logging, RedisIntegration(), DramatiqIntegration()],
    environment="staging",
    send_default_pii=True,
)
