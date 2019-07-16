import logging

from django.core.management.base import BaseCommand
from sharekiosk_backend.core import tasks

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    """
    Management command for deleting old django-apscheduler job executions.
    """

    help = "Delete old django-apscheduler job executions."

    def add_arguments(self, parser):
        max_age = 604_800
        parser.add_argument(
            "--max_age",
            dest="max_age",
            default=max_age,
            help=f"The maximum age in seconds (defaults to {max_age} or 7 days). Job executions that are older "
            "than this will be deleted from the database.",
        )

    def handle(self, *args, **options):
        max_age = int(options["max_age"])
        logger.info(
            f"Deleting all django-apscheduler job executions older than {max_age} seconds..."
        )

        tasks.delete_old_job_executions.send_with_options(
            kwargs={"max_age": max_age}, log_failures=True
        )

        logger.info(f"Job execution deletion has been scheduled in the background!")
