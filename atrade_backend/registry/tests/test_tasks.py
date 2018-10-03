from unittest import mock

from ...registry.models import Holdings
from ...clients.tests.factories import IndividualClientFactory
from ...registry.tasks import pull_holdings


def test_pull_holdings(get_holdings_sample):
    with mock.patch(
        "atrade_backend.registry.tasks.coreapi.Client.action",
        autospec=True,
        return_value=get_holdings_sample,
    ):
        assert len(Holdings.objects.all()) == 0

        IndividualClientFactory.create()
        pull_holdings()

        assert len(Holdings.objects.all()) == len(get_holdings_sample)
