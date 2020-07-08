from .staging import *  # noqa

# Sentry
# ------------------------------------------------------------------------------
sentry_sdk.init(
    dsn=SENTRY_DSN,
    integrations=[sentry_logging, RedisIntegration(), DramatiqIntegration()],
    environment="new-production",
    send_default_pii=True,
    before_send=mute_rate_limit_exceeded,
)
