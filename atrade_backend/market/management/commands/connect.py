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
    default_connection = None

    logging.basicConfig(
        level=logging.WARNING,
        format="%(asctime)s - %(threadName)s - %(module)s - %(levelname)s - %(message)s",
    )

    def __init__(self, stdout=None, stderr=None, no_color=False):
        try:
            self.default_connection = settings.default_connection_name
        except ImproperlyConfigured:
            # No default defined, continue
            pass

        super().__init__(stdout=stdout, stderr=stderr, no_color=no_color)

    def add_arguments(self, parser):
        parser.add_argument(
            "--connection",
            default=self.default_connection,
            help=f"the configuration settings to use for the connection (default: '{self.default_connection}')",
        )

        parser.add_argument(
            "-new_session",
            action="store_true",
            help=f"reset sequence numbers and start a new session",
        )

    def handle(self, *args, **options):

        connection = options.get("connection", self.default_connection)
        if connection is None:
            raise ImproperlyConfigured(
                f"More than one connection has been configured using the 'SETTINGS' configuration option. "
                f"You MUST specify which connection to connect to using the '--connection' command line option."
            )

        fix_pipeline = BasePipeline(
            connection_name=connection, new_session=options.get("new_session", False)
        )

        try:
            fix_pipeline.start().result()

        except futures.TimeoutError as e:
            logger.error(e)
            sys.exit(os.EX_UNAVAILABLE)

        except KeyboardInterrupt:
            logger.info("Received keyboard interrupt!")
            sys.exit(os.EX_OK)

        except futures.CancelledError as e:
            logger.error(f"Cancelled: connection terminated abnormally! ({e})")
            sys.exit(os.EX_UNAVAILABLE)

        except ImproperlyConfigured as e:
            logger.error(e)
            sys.exit(
                os.EX_OK
            )  # User needs to fix config issue before restart is attempted

        except Exception as e:
            logger.exception(e)
            sys.exit(os.EX_UNAVAILABLE)

        finally:
            try:
                fix_pipeline.stop().result()
            except futures.CancelledError as e:
                logger.error(f"Cancelled: session terminated abnormally! ({e})")
                sys.exit(os.EX_UNAVAILABLE)
