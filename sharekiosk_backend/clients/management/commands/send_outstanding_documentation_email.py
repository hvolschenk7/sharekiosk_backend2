import logging

from django.core.management.base import BaseCommand
from ...tasks import send_outstanding_documentation_notification
logger = logging.getLogger(__name__)


class Command(BaseCommand):
    """
    Management command for sending outstanding documentation notification.
    """

    help = "Send outstanding documentation notification."

    def handle(self, *args, **options):
        send_outstanding_documentation_notification()

