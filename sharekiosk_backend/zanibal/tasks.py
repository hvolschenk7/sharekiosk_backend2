import logging
from random import randint
from time import sleep

import coreapi
from coreapi import exceptions

import dramatiq
from django.conf import settings
from django.db import transaction
from django_tenants.utils import get_public_schema_name
from redis import Redis

from sharekiosk_backend.brokers.models import Broker
from ..core.logging.redis import RedisHandler
from ..zanibal.api import transports
from config.settings.base import REDIS_LOGGER
from . import models as zanibal_models

logger = logging.getLogger(__name__)
redis_logger = logging.getLogger(REDIS_LOGGER)


@dramatiq.actor(max_retries=0, time_limit=1_800_000)  # Timeout after 30 mins
@transaction.non_atomic_requests
def sync_clients_from_zanibal_backend(ids):

    # Migrations should always be run against the public schema.
    Broker.objects.get(schema_name=get_public_schema_name()).activate()

    auth = coreapi.auth.BasicAuthentication(
        username=settings.ZANIBAL_API_USERNAME, password=settings.ZANIBAL_API_PASSWORD
    )

    api_client = coreapi.Client(transports=[transports.ZanibalHTTPTransport(auth=auth)])

    for zanibal_id in zanibal_models.ZanibalClientID.objects.filter(
        id__in=[int(id_) for id_ in ids]
    ).values_list("zanibal_id", flat=True):

        # Wait a random length of time to avoid overloading the Zanibal server
        sleep(randint(250, 500) / 1000)
        try:
            zanibal_models.ZanibalClientID.sync_client_form_zanibal_backend(
                zanibal_id, api_client
            )
        except exceptions.ErrorMessage as e:
            redis_logger.error(
                f"Error retrieving client '{zanibal_id}': {e.error['msgCode']}"
            )

    redis_client = Redis.from_url(settings.REDIS_URL)
    handler = RedisHandler(redis=redis_client)
    log_records = handler.flush()
    return log_records
