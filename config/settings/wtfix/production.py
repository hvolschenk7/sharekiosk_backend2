from .staging import *  # noqa

# Sentry
# ------------------------------------------------------------------------------
sentry_sdk.init(
    dsn=SENTRY_DSN,
    integrations=[sentry_logging, RedisIntegration(), DramatiqIntegration()],
    environment="production",
    send_default_pii=True,
)
