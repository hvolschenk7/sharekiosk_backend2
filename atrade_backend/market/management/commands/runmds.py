from asyncio import futures
import logging

from django.core.management.base import BaseCommand

from wtfix.pipeline import BasePipeline

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Runs market data server."
    logging.basicConfig(
        level=logging.WARNING,
        format="%(asctime)s - %(threadName)s - %(module)s - %(levelname)s - %(message)s",
    )

    def handle(self, *args, **options):

        fix_pipeline = BasePipeline()
        try:
            fix_pipeline.start().result()
        except KeyboardInterrupt:
            logger.info("Received keyboard interrupt!")
            fix_pipeline.stop().result()
        except futures.CancelledError:
            logger.error("Cancelled: session terminated abnormally!")
