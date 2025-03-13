from collections import defaultdict
from typing import Mapping

from cacheops import cached_as
from datetime import datetime
from django.conf import settings

from sharekiosk_backend.clients.models import Client
from sharekiosk_backend.registry.models import Account

import logging

logger = logging.getLogger(__name__)


def get_datetime_from_registry_date_string(date_string: str):
    """
    Registry serialize dates to .NET JSON string representation. This function converts the string to
    a Python date.datetime.

    :param date_string: Date string that is either in format '/Date(time_in_millis_times_1000)/' or
                        '\\/Date(time_in_millis_times_1000)\\/ (with the '\' escape character).  # noqa
    :return: The timezone-aware datetime.datetime object for the date.
    """
    offset = 0
    if date_string.startswith("\\"):
        offset = 1

    milliseconds = float(date_string[6 + offset : -(2 + offset)]) / 1000
    return datetime.fromtimestamp(int(milliseconds), tz=settings.DEFAULT_UTC_TIMEZONE)


def get_registry_date_string_from_datetime(date: datetime):
    return f"/Date({int(date.timestamp() * 1000)})/"


client_account_cache = defaultdict(list)
last_invalidation = None


def get_cached_client_accounts() -> Mapping:
    """
    Maintains a local cache of all accounts and their associated client_ids that currently exist in the database.

    This can be used to speed up client account ID lookups as we do not need to check for existence via
    individual DB queries. Relies on django-cacheops to invalidate the cache as appropriate.

    :return: A dictionary of client_ids with a list of the account ids that are currently linked to them.
    """
    @cached_as(Account)
    def fetch_client_accounts():
        logger.info("Fetching client accounts from DB")
        client_account_map = defaultdict(list)
        # Query and Cache
        try:
            for account_id, cliend_id in Account.objects.values_list("id", "client_id"):
                client_account_map[cliend_id].append(account_id)
            logger.info(f"Fetched {len(client_account_map)} client accounts from DB")
        except Exception as e:
            logger.error(f"Error fetching client accounts from DB: {e}")
            raise
        return client_account_map
    return fetch_client_accounts()
