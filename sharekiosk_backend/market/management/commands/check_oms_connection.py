import logging

from django.core.management.base import BaseCommand

from sharekiosk_backend.core.models import ConnectionStatus
from sharekiosk_backend.market.tasks import check_oms_connection

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    """
    Management command for checking the connection to the 4AX order management server.
    """

    help = "Check connection to 4AX order management server."

    def handle(self, *args, **options):
        connection = check_oms_connection()

        if connection.status == ConnectionStatus.STATUS_CHOICES.online:
            self.stdout.write(self.style.SUCCESS(f"Connection is up: {connection}."))
        else:
            self.stdout.write(self.style.ERROR(f"Connection is down: {connection}."))
