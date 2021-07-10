import factory.fuzzy
from factory import Faker
from factory.django import DjangoModelFactory

from sharekiosk_backend.clients.tests.factories import MarketOrderFactory
from sharekiosk_backend.market.models_import_conflicts import ExecutionReport, Fee


class ExecutionReportFactory(DjangoModelFactory):

    client_order = factory.SubFactory(MarketOrderFactory)
    exec_type = factory.fuzzy.FuzzyChoice(
        [choice[0] for choice in ExecutionReport.TYPE_CHOICES]
    )

    order_id = factory.LazyAttribute(lambda obj: obj.client_order.id)
    cl_ord_id = factory.LazyAttribute(lambda obj: obj.client_order.id)
    orig_cl_ord_id = factory.LazyAttribute(lambda obj: obj.client_order.id)

    account = factory.LazyAttribute(lambda obj: obj.client_order.account)
    security = factory.LazyAttribute(lambda obj: obj.client_order.security)
    type = factory.LazyAttribute(lambda obj: obj.client_order.type)
    price = factory.LazyAttribute(lambda obj: obj.client_order.price)
    side = factory.LazyAttribute(lambda obj: obj.client_order.side)

    time_in_force = factory.LazyAttribute(lambda obj: obj.client_order.time_in_force)
    status = factory.fuzzy.FuzzyChoice(
        # TODO: Map execution report status to the market order's status?
        [choice[0] for choice in ExecutionReport.STATUS_CHOICES]
    )

    class Meta:
        model = ExecutionReport


class FeeFactory(DjangoModelFactory):

    execution_report = factory.SubFactory(ExecutionReportFactory)
    amount = Faker("pydecimal", left_digits=4, right_digits=2, positive=True)

    class Meta:
        model = Fee
