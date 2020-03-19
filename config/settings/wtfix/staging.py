import sentry_sdk
from sentry_dramatiq import DramatiqIntegration
from sentry_sdk.integrations.redis import RedisIntegration

from .base import *  # noqa
from ..staging import sentry_logging, mute_rate_limit_exceeded

# Sentry
# ------------------------------------------------------------------------------
SENTRY_DSN = os.getenv("SENTRY_DSN")

sentry_sdk.init(
    dsn=SENTRY_DSN,
    integrations=[sentry_logging, RedisIntegration(), DramatiqIntegration()],
    environment="staging",
    send_default_pii=True,
    before_send=mute_rate_limit_exceeded,
)
