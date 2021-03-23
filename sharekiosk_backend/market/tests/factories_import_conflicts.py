import factory.fuzzy
from factory import Faker
from factory.django import DjangoModelFactory

from sharekiosk_backend.clients.tests.factories import (
    MarketOrderFactory,
    CompanyClientFactory,
)
from sharekiosk_backend.market.models_import_conflicts import ExecutionReport, Fee
from sharekiosk_backend.market.tests.factories import SecurityFactory


class ExecutionReportFactory(DjangoModelFactory):

    client_order = factory.SubFactory(MarketOrderFactory)
    client = factory.SubFactory(CompanyClientFactory)
    security = factory.SubFactory(SecurityFactory)

    class Meta:
        model = ExecutionReport


class FeeFactory(DjangoModelFactory):

    execution_report = factory.SubFactory(ExecutionReportFactory)
    amount = Faker("pydecimal", left_digits=4, right_digits=2, positive=True)

    class Meta:
        model = Fee
