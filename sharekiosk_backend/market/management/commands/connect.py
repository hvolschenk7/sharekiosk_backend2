import asyncio
import os
import signal
import sys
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

    _shutting_down = asyncio.Event()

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

    async def graceful_shutdown(self, pipeline, sig_name=None, error=None):
        if pipeline.stopping_event.is_set():
            # Nothing to do
            return

        if self._shutting_down.is_set():
            # Only try to shut down once
            logger.warning(
                f"Shutdown already in progress! Ignoring signal '{sig_name}'."
            )
            return

        self._shutting_down.set()

        if sig_name is not None:
            logger.info(f"Received signal {sig_name}! Initiating graceful shutdown...")
        else:
            logger.info(f"Initiating graceful shutdown...")

        await pipeline.stop(error=error)

    def _capture_exception(self, e):
        logger.exception(e)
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
        exit_code = os.EX_OK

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
                        lambda: asyncio.create_task(
                            self.graceful_shutdown(fix_pipeline, sig_name=sig_name)
                        ),
                    )

                await fix_pipeline.start()

            except ImproperlyConfigured as e:
                self._capture_exception(e)
                # User needs to fix config issue before restart is attempted. Set os.EX_OK so that system process
                # monitors like Supervisor do not attempt a restart immediately.
                await self.graceful_shutdown(fix_pipeline, error=e)

            except KeyboardInterrupt:
                logger.info("Received keyboard interrupt!")
                await self.graceful_shutdown(fix_pipeline)

            except Exception as e:
                self._capture_exception(e)
                await self.graceful_shutdown(fix_pipeline, error=e)
                exit_code = os.EX_UNAVAILABLE  # Abnormal termination

            finally:
                # Report tasks that are still running after shutdown.
                tasks = [
                    task
                    for task in asyncio.all_tasks()
                    if task is not asyncio.current_task() and not task.cancelled()
                ]

                if tasks:
                    task_output = "\n".join(str(task) for task in tasks)
                    logger.warning(
                        f"There are still {len(tasks)} tasks running that have not been cancelled! "
                        f"Cancelling them now...\n{task_output}."
                    )

                    for task in tasks:
                        task.cancel()

                sys.exit(exit_code)
