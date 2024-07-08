from django.core.management.base import BaseCommand
from django.conf import settings


class Command(BaseCommand):
    help = 'Export GCP_BUCKET_NAME environment variable'

    def handle(self, *args, **kwargs):
        self.stdout.write(f'export GCP_BUCKET_NAME="{settings.GCP_BUCKET_NAME}"')
