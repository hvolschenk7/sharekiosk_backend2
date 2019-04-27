import os
import sys
from asyncio import futures
import logging

from django.core.management.base import BaseCommand
from wtfix.conf import settings
from wtfix.core.exceptions import ImproperlyConfigured

from wtfix.pipeline import BasePipeline

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Connect to a FIX server."
    default_session = None

    logging.basicConfig(
        level=logging.WARNING,
        format="%(asctime)s - %(threadName)s - %(module)s - %(levelname)s - %(message)s",
    )

    def __init__(self, stdout=None, stderr=None, no_color=False):
        try:
            self.default_session = settings.default_session_name
        except ImproperlyConfigured:
            # No default defined, continue
            pass

        super().__init__(stdout=stdout, stderr=stderr, no_color=no_color)

    def add_arguments(self, parser):
        parser.add_argument(
            "--session",
            dest="session",
            help=f"the session to connect to (default: '{self.default_session}')",
        )

    def handle(self, *args, **options):

        session = options.get("session", self.default_session)
        if session is None:
            raise ImproperlyConfigured(
                f"More than one session has been configured using the 'SETTINGS' configuration option. "
                f"You MUST specify which session to connect to using the '--session' command line option."
            )

        fix_pipeline = BasePipeline(session_name=session)

        try:
            fix_pipeline.start().result()

        except futures.TimeoutError as e:
            logger.error(e)
            sys.exit(os.EX_UNAVAILABLE)

        except KeyboardInterrupt:
            logger.info("Received keyboard interrupt!")
            sys.exit(os.EX_OK)

        except futures.CancelledError as e:
            logger.error(f"Cancelled: session terminated abnormally! ({e})")
            sys.exit(os.EX_UNAVAILABLE)

        finally:
            try:
                fix_pipeline.stop().result()
            except futures.CancelledError as e:
                logger.error(f"Cancelled: session terminated abnormally! ({e})")
                sys.exit(os.EX_UNAVAILABLE)
