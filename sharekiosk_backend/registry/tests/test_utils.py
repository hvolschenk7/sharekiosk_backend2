from datetime import datetime
from unittest import mock

import pytest
from django.conf import settings
from django.utils import timezone

from .factories import AccountFactory
from .. import utils
from ..utils import get_cached_client_accounts
from ...clients.tests.factories import IndividualClientFactory


def test_get_datetime_from_registry_date_string():
    time = utils.get_datetime_from_registry_date_string("/Date(1537961150000)/")
    assert time == datetime.fromtimestamp(1_537_961_150, tz=settings.DEFAULT_UTC_TIMEZONE)


def test_get_registry_date_string_from_datetime():
    time = datetime.fromtimestamp(
        (int(timezone.now().timestamp())), tz=settings.DEFAULT_UTC_TIMEZONE
    )  # Get integer timestamp for comparison
    assert (
        utils.get_registry_date_string_from_datetime(time)
        == f"/Date({int(time.timestamp() * 1000)})/"
    )


def test_conversion_is_commutative():
    time = datetime.fromtimestamp(
        (int(timezone.now().timestamp())), tz=settings.DEFAULT_UTC_TIMEZONE
    )  # Get integer timestamp for comparison
    assert time == utils.get_datetime_from_registry_date_string(
        utils.get_registry_date_string_from_datetime(time)
    )


@pytest.mark.django_db
def test_get_cached_client_accounts_caches_db_results(request):
    account = AccountFactory.create()
    request.addfinalizer(account.client.delete)
    request.addfinalizer(account.delete)

    cached_values = get_cached_client_accounts()

    assert account.client.id in cached_values
    assert cached_values[account.client.id][0] == account.id

    with mock.patch(
        "sharekiosk_backend.clients.queries.ClientQueryset.all"
    ) as all_mock:
        get_cached_client_accounts()

        assert not all_mock.called


@pytest.mark.django_db
def test_get_cached_client_accounts_client_changes_invalidates_cache(request):
    account = AccountFactory.create()
    request.addfinalizer(account.client.delete)
    request.addfinalizer(account.delete)

    cached_values = get_cached_client_accounts()

    assert account.client.id in cached_values
    assert cached_values[account.client.id][0] == account.id

    client = IndividualClientFactory.create()
    request.addfinalizer(client.delete)

    with mock.patch(
        "sharekiosk_backend.registry.models.Account.objects.values_list"
    ) as all_mock:
        get_cached_client_accounts()

        assert all_mock.call_count == 1


@pytest.mark.django_db
def test_get_cached_client_accounts_account_changes_invalidates_cache(request):
    account = AccountFactory.create()
    request.addfinalizer(account.client.delete)
    request.addfinalizer(account.delete)

    cached_values = get_cached_client_accounts()

    assert account.client.id in cached_values
    assert cached_values[account.client.id][0] == account.id

    another_account = AccountFactory.create()
    request.addfinalizer(another_account.delete)

    with mock.patch(
        "sharekiosk_backend.registry.models.Account.objects.values_list"
    ) as all_mock:
        get_cached_client_accounts()

        assert all_mock.call_count == 1
