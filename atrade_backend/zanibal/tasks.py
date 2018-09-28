from __future__ import absolute_import, unicode_literals

import logging
from random import randint
from time import sleep

import coreapi
from coreapi import exceptions

import dramatiq
from django.conf import settings
from django.db import transaction
from redis import Redis

from atrade_backend.common.logging.redis import RedisHandler
from atrade_backend.zanibal.api import transports
from config.settings.base import REDIS_LOGGER
from . import models as zanibal_models

logger = logging.getLogger(__name__)
redis_logger = logging.getLogger(REDIS_LOGGER)


def should_retry(retries_so_far, exception):
    # tenacious will take care of retries, so always abandon a sync if an exception is raised.
    return False


@dramatiq.actor(retry_when=should_retry, time_limit=900000)
@transaction.non_atomic_requests
def sync_clients_from_zanibal_backend(ids):
    auth = coreapi.auth.BasicAuthentication(
        username=settings.ZANIBAL_API_USERNAME, password=settings.ZANIBAL_API_PASSWORD
    )

    api_client = coreapi.Client(transports=[transports.ZanibalHTTPTransport(auth=auth)])

    for zanibal_id in zanibal_models.ZanibalClientID.objects.filter(
        id__in=[int(id) for id in ids]
    ).values_list("zanibal_id", flat=True):

        # Wait a random length of time between to avoid overloading the Zanibal server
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


# @app.task(bind=True)
# def sync_client_form_zanibal_backend(self, client_id, api_client):
#
#     wait_time = randint(100, 500) / 1000
#     logger.info(f"Waiting {wait_time} milliseconds...")
#     sleep(wait_time)
#
#     logger.info(f"Getting data for client {client_id}")
#     client_data = api_client.get(
#         f"{settings.ZANIBAL_BACKEND_URL}{settings.ZANIBAL_API_ENDPOINT}/security/customer/id/{client_id}",
#         format="json",
#     )
#
#     errors = {}
#     # Deserialize client
#     serializer = serializers.ClientSerializerVersion1(data=client_data)
#
#     if serializer.is_valid():
#         validated_data = serializer.validated_data
#     else:
#         errors[serializer.__class__.__name__] = serializer.errors
#         validated_data = {}
#
#     if "nexofKin" in client_data:
#         # Deserialize alternate contact
#         serializer = serializers.AlternateContactSerializerV1(data=client_data)
#         if serializer.is_valid():
#             validated_data["alternate_contact"] = {**serializer.validated_data}
#         else:
#             errors[serializer.__class__.__name__] = serializer.errors
#             validated_data = {}
#
#         if errors:
#             ZanibalClientID._log_serialization_errors(errors, client_data)
#             return
#
#     flat_data = NestingSerializerMixin.flatten_json_data(
#         validated_data, root_prefix="client"
#     )
#
#     logger.info("Updating database...")
#     ZanibalClientID.validated_client_upsert(flat_data)
#     logger.info("Done!")
