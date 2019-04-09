import logging

from django.core.management.base import BaseCommand
from django_dramatiq import tasks

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    """
    Management command for deleting old dramatiq tasks.
    """

    help = "Delete old dramatiq tasks."

    def add_arguments(self, parser):
        max_age = 604_800
        parser.add_argument(
            "--max_age",
            dest="max_age",
            default=max_age,
            help=f"The maximum age in seconds (defaults to {max_age} or 7 days). Tasks that are older than this "
            "will be deleted from the database.",
        )

    def handle(self, *args, **options):
        max_age = int(options["max_age"])
        logger.info(f"Deleting all dramatiq tasks older than {max_age} seconds...")

        tasks.delete_old_tasks.send_with_options(
            kwargs={"max_task_age": max_age}, log_failures=True
        )

        logger.info(f"Task deletion has been scheduled in the background!")
