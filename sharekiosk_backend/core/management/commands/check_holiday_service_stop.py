import logging

from django.core.management.base import BaseCommand
from sharekiosk_backend.core import tasks

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    """
    Management command for checking if services should be stopped due to public holidays.
    """

    help = "Check if today is a public holiday and stop market data and order management services if the closing time has been reached."

    def handle(self, *args, **options):
        logger.info("Checking if services should be stopped for public holiday...")
        
        tasks.scheduled_holiday_service_stop.send()