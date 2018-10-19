import logging

import dramatiq

logger = logging.getLogger(__name__)


class SentryMiddleware(dramatiq.Middleware):
    def __init__(self, raven_client):
        self.raven_client = raven_client

    def after_process_message(self, broker, message, *, result=None, exception=None):
        if exception is not None:
            self.raven_client.captureException()


class LoggingMiddleware(dramatiq.Middleware):
    def after_process_message(self, broker, message, *, result=None, exception=None):
        """
        Ensure that message failures (e.g. as a result of timeout or retry limits) are also logged.
        """
        if message.failed and "log_failures" in message._message.options:
            # Log message failures - will also be reported via Sentry if Sentry has been defined as a logging handler
            # with level 'ERROR'.
            logger.error(
                f"Dramatiq task '{message}' (ID: {message._message.message_id}) failed after "
                f"{message._message.options.get('retries', 0)} retries: {exception}."
            )
