from collections import defaultdict
from typing import Mapping

import cachalot
from datetime import datetime
from django.utils import timezone
from datetime import timezone as timezone_infor

from sharekiosk_backend.clients.models import Client
from sharekiosk_backend.registry.models import Account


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
    return datetime.fromtimestamp(int(milliseconds), tz=timezone_infor.utc)


def get_registry_date_string_from_datetime(date: datetime):
    return f"/Date({int(date.timestamp() * 1000)})/"


client_account_cache = defaultdict(list)
last_invalidation = None


def get_cached_client_accounts() -> Mapping:
    """
    Maintains a local cache of all accounts and their associated client_ids that currently exist in the database.

    This can be used to speed up client account ID lookups as we do not need to check for existence via
    individual DB queries. Relies on django-cachalot to invalidate the cache as appropriate.

    :return: A dictionary of client_ids with a list of the account ids that are currently linked to them.
    """
    global client_account_cache
    global last_invalidation

    ts = cachalot.api.get_last_invalidation(Client, Account)
    if not last_invalidation or last_invalidation < ts:
        # Invalidate cache
        last_invalidation = ts
        client_account_cache.clear()

        # Add the accounts that are linked to each client_id
        for account_id, client_id in Account.objects.values_list(
            "id", "client_id"
        ).all():
            client_account_cache[client_id].append(account_id)

            # Multiple accounts per client is not currently supported
            assert len(client_account_cache[client_id]) == 1

    return client_account_cache
