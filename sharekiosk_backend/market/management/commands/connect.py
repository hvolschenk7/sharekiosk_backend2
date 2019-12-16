import asyncio
import os
import signal
import sys
from asyncio import futures
import logging

from django.core.management.base import BaseCommand
from wtfix.conf import settings
from wtfix.core.exceptions import ImproperlyConfigured

from wtfix.pipeline import BasePipeline
from wtfix.protocol.contextlib import connection_manager

logger = settings.logger


class Command(BaseCommand):
    help = "Connect to a FIX server."

    logging.basicConfig(
        level=settings.LOGGING_LEVEL,
        format="%(asctime)s - %(threadName)s - %(module)s - %(levelname)s - %(message)s",
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--connection",
            default="default",
            help="the configuration settings to use for the connection (default: 'default')",
        )

        parser.add_argument(
            "-new_session",
            action="store_true",
            help=f"reset sequence numbers and start a new session",
        )

    async def graceful_shutdown(self, sig_name_, pipeline):
        logger.info(f"Received signal {sig_name_}! Initiating shutdown...")

        try:
            task = pipeline.stop()
            await task
            task.cancel()  # Terminate the task once we're done

        except futures.CancelledError as e:
            logger.error(f"Cancelled: connection terminated abnormally! ({e})")
            sys.exit(os.EX_UNAVAILABLE)

    def _capture_exception(self, e):

        try:
            from sentry_sdk import capture_exception

            capture_exception(e)

        except ModuleNotFoundError:
            # Sentry not available - skip
            pass

    def handle(self, *args, **options):
        asyncio.run(self.run_pipeline(**options))

    async def run_pipeline(self, **options):

        connection = options["connection"]
        with connection_manager(connection) as conn:

            fix_pipeline = BasePipeline(
                connection_name=conn.name, new_session=options.get("new_session", False)
            )

            try:
                # Graceful shutdown on termination signals.
                # https://docs.python.org/3.7/library/asyncio-eventloop.html#set-signal-handlers-for-sigint-and-sigterm
                loop = asyncio.get_running_loop()
                for sig_name in {"SIGINT", "SIGTERM"}:
                    loop.add_signal_handler(
                        getattr(signal, sig_name),
                        lambda: asyncio.ensure_future(
                            self.graceful_shutdown(sig_name, fix_pipeline)
                        ),
                    )

                await fix_pipeline.start()

            except futures.TimeoutError as e:
                logger.error(e)
                self._capture_exception(e)

                sys.exit(os.EX_UNAVAILABLE)

            except KeyboardInterrupt:
                logger.info("Received keyboard interrupt!")
                sys.exit(os.EX_OK)

            except futures.CancelledError as e:
                logger.error(f"Cancelled: connection terminated abnormally! ({e})")
                self._capture_exception(e)

                sys.exit(os.EX_UNAVAILABLE)

            except ImproperlyConfigured as e:
                logger.error(e)
                self._capture_exception(e)

                sys.exit(
                    os.EX_OK
                )  # User needs to fix config issue before restart is attempted

            except Exception as e:
                logger.exception(e)
                self._capture_exception(e)

                sys.exit(os.EX_UNAVAILABLE)

            finally:
                try:
                    await fix_pipeline.stop()
                except futures.CancelledError as e:
                    logger.error(f"Cancelled: session terminated abnormally! ({e})")
                    self._capture_exception(e)

                    sys.exit(os.EX_UNAVAILABLE)
