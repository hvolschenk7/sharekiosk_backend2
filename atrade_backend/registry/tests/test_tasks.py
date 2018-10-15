from unittest import mock

from ..api.serializers import HoldingsSerializerV1
from ...registry.models import Holdings
from ...clients.tests.factories import IndividualClientFactory
from ...registry import tasks


def test_save_records(get_holdings_sample):
    count = tasks._save_records(get_holdings_sample, HoldingsSerializerV1)
    assert count == 1
    assert Holdings.objects.all().count() == 3


def test_pull_holdings(get_holdings_sample):
    with mock.patch(
        "atrade_backend.registry.tasks.coreapi.Client.action",
        autospec=True,
        return_value=get_holdings_sample,
    ):
        assert len(Holdings.objects.all()) == 0

        IndividualClientFactory.create()
        assert tasks.pull_holdings() == 1

        assert len(Holdings.objects.all()) == len(get_holdings_sample)
