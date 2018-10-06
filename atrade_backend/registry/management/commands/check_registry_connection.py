import logging

from django.core.management.base import BaseCommand

from ....registry.tasks import check_registry_connection

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = "Check connection to 4AX registry."

    def handle(self, *args, **options):
        check_registry_connection()
