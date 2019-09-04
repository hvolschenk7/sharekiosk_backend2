import logging

import dramatiq

logger = logging.getLogger(__name__)


class LoggingMiddleware(dramatiq.Middleware):
    def after_process_message(self, broker, message, *, result=None, exception=None):
        """
        Ensure that message failures (e.g. as a result of timeout or retry limits) are also logged.
        """
        if message.failed and "log_failures" in message._message.options:
            # Log message failures - will also be reported via Sentry.
            logger.error(
                f"Dramatiq task '{message}' (ID: {message._message.message_id}) failed after "
                f"{message._message.options.get('retries', 0)} retries: {exception}."
            )
