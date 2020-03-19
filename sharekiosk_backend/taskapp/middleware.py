import logging

import dramatiq

logger = logging.getLogger(__name__)


class LogFailuresMiddleware(dramatiq.Middleware):
    def after_process_message(self, broker, message, *, result=None, exception=None):
        """
        Ensure that message failures (e.g. as a result of timeout or retry limits) are logged.

        Note that a Dramatiq message 'fails' only after all of its retry attempts have been exhausted (i.e. failures
        on individual retries will not be logged, only the last one that causes Dramatiq to give up).
        """
        if message.failed:
            logger.error(
                f"Dramatiq task '{message}' failed after {message._message.options.get('retries', 0)} retries - "
                f"giving up! Exception: {exception}.",
                extra={"dramatiq_message": message.asdict()},
            )
