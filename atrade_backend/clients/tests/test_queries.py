from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from atrade_backend.market.tests.factories import SecurityFactory
from atrade_backend.registry.models import Transaction
from atrade_backend.registry.tests.factories import TransactionFactory
from ...clients.models import Client, DocumentType, MarketOrder
from ...clients.tests.factories import (
    IndividualClientFactory,
    CompanyClientFactory,
    TrustClientFactory,
    DocumentTypeFactory,
    IndividualFactory,
    MarketOrderFactory,
    ClientGroupFixtureFactory,
)


class TestClientQueryset:
    def test_fica_compliant(self):

        fica_approved = IndividualClientFactory.create()
        fica_approved.juristic_person.fica_compliant = True
        fica_approved.juristic_person.save()

        CompanyClientFactory.create()
        TrustClientFactory.create()
        assert Client.objects.fica_compliant().count() == 1

    def test_not_fica_compliant(self):

        IndividualClientFactory.create_batch(3)
        CompanyClientFactory.create()
        TrustClientFactory.create()
        assert Client.objects.not_fica_compliant().count() == 5


class TestDocumentTypeQueryset:
    def test_apply_filter_string_no_filter(self):
        DocumentTypeFactory.create_batch(3, juristic_person_type="", required=False)
        individual = IndividualFactory.build()
        assert len(DocumentType.objects.get_document_types(individual)) == 3

    def test_apply_filter_string_not_none_no_match(self):
        doc_types = DocumentTypeFactory.create_batch(
            3, juristic_person_type="", required=False
        )
        individual = IndividualFactory.build()

        doc_types[0].filter_string = "date_of_death"
        doc_types[0].save()
        assert len(DocumentType.objects.get_document_types(individual)) == 2

    def test_apply_filter_string_not_none_match(self):
        doc_types = DocumentTypeFactory.create_batch(
            3, juristic_person_type="", required=False
        )
        individual = IndividualFactory.build(date_of_death=timezone.now())

        doc_types[0].filter_string = "date_of_death"
        doc_types[0].save()
        assert len(DocumentType.objects.get_document_types(individual)) == 3

    def test_apply_filter_string_value_no_match(self):
        doc_types = DocumentTypeFactory.create_batch(
            3, juristic_person_type="", required=False
        )
        individual = IndividualFactory.build(nationality="GB")

        doc_types[0].filter_string = "nationality=ZA"
        doc_types[0].save()
        assert len(DocumentType.objects.get_document_types(individual)) == 2

    def test_apply_filter_string_value_match(self):
        doc_types = DocumentTypeFactory.create_batch(
            3, juristic_person_type="", required=False
        )
        individual = IndividualFactory.build(nationality="ZA")

        doc_types[0].filter_string = "nationality=ZA"
        doc_types[0].save()
        assert len(DocumentType.objects.get_document_types(individual)) == 3

    def test_apply_filter_string_value_multiple_match(self):
        doc_types = DocumentTypeFactory.create_batch(
            3, juristic_person_type="", required=False
        )
        individual = IndividualFactory.build(
            date_of_death=timezone.now(), nationality="ZA"
        )

        doc_types[0].filter_string = "date_of_death,nationality=ZA"
        doc_types[0].save()
        assert len(DocumentType.objects.get_document_types(individual)) == 3

    def test_apply_filter_string_value_multiple_match2(self):
        with pytest.raises(ValueError):
            doc_types = DocumentTypeFactory.create_batch(
                3, juristic_person_type="", required=False
            )
            individual = IndividualFactory.build(
                date_of_death=timezone.now(), nationality="ZA"
            )

            doc_types[0].filter_string = "nationality=ZA=parse_error, date_of_death"
            doc_types[0].save()
            DocumentType.objects.get_document_types(individual)


class TestMarketOrderQueryset:
    def test_booked_returns_correct_instances(self):
        MarketOrderFactory.create_batch(2, status=MarketOrder.STATUS_CHOICES.booked)
        MarketOrderFactory.create_batch(3, status=MarketOrder.STATUS_CHOICES.pending)

        assert len(MarketOrder.objects.booked()) == 2

    def test_pending_returns_correct_instances(self):
        MarketOrderFactory.create_batch(2, status=MarketOrder.STATUS_CHOICES.pending)
        MarketOrderFactory.create_batch(3, status=MarketOrder.STATUS_CHOICES.submitted)

        assert len(MarketOrder.objects.pending()) == 2

    def test_in_processing_returns_correct_instances(self):
        MarketOrderFactory.create_batch(2, status=MarketOrder.STATUS_CHOICES.pending)
        MarketOrderFactory.create_batch(3, status=MarketOrder.STATUS_CHOICES.submitted)

        assert len(MarketOrder.objects.in_processing()) == 5

    def test_weighted_average_price(self):
        security = SecurityFactory.create()
        client = CompanyClientFactory.create()
        buy_10 = MarketOrderFactory.create(
            client=client,
            security=security,
            side=MarketOrder.SIDE_CHOICES.buy,
            order_id="123",
            average_price=10.00,
            quantity_filled=10,
        )

        buy_20 = MarketOrderFactory.create(
            client=client,
            security=security,
            side=MarketOrder.SIDE_CHOICES.buy,
            order_id="abc",
            average_price=20.00,
            quantity_filled=20,
        )

        assert float(
            MarketOrder.objects.weighted_average_price(client.id, security.id)
        ) == float((10 * 10 + 20 * 20) / 30)

    def test_unsettled_orders(self):

        security = SecurityFactory.create()
        client = CompanyClientFactory.create()
        today = timezone.now().date()

        old_buy = MarketOrderFactory.create(
            client=client,
            security=security,
            side=MarketOrder.SIDE_CHOICES.buy,
            order_id="123",
            average_price=10.00,
            quantity_filled=10,
            expire_date=today - timedelta(days=1),
        )

        open_buy = MarketOrderFactory.create(
            client=client,
            security=security,
            side=MarketOrder.SIDE_CHOICES.buy,
            order_id="abc",
            average_price=20.00,
            quantity_filled=20,
            expire_date=today + timedelta(days=1),
        )

        open_sell = MarketOrderFactory.create(
            client=client,
            security=security,
            side=MarketOrder.SIDE_CHOICES.sell,
            order_id="abc",
            average_price=20.00,
            quantity_filled=20,
            expire_date=today + timedelta(days=1),
        )

        cancelled_buy = MarketOrderFactory.create(
            client=client,
            security=security,
            side=MarketOrder.SIDE_CHOICES.buy,
            order_id="abc",
            average_price=20.00,
            quantity_filled=20,
            expire_date=today + timedelta(days=1),
            status=MarketOrder.STATUS_CHOICES.cancelled_pre_submit,
        )

        open_buys = MarketOrder.objects.orders_touched_since_previous_sync(
            client.id, MarketOrder.SIDE_CHOICES.buy
        )
        assert len(open_buys) == 1

        assert open_buys[0] == open_buy

        open_sells = MarketOrder.objects.orders_touched_since_previous_sync(
            client.id, MarketOrder.SIDE_CHOICES.sell
        )
        assert len(open_sells) == 1

        assert open_sells[0] == open_sell

    def test_unsettled_orders_quantity_remaining_buy_with_no_settled_legs_equals_full_estimate(
        self, fee_fixtures
    ):

        security = SecurityFactory.create()
        client = CompanyClientFactory.create(
            client_group=ClientGroupFixtureFactory.create(
                index=2
            )  # Institutional client for easier fee calcs
        )
        today = timezone.now().date()

        open_buy = MarketOrderFactory.create(
            client=client,
            security=security,
            side=MarketOrder.SIDE_CHOICES.buy,
            order_id="abc",
            average_price=20.00,
            quantity_filled=20,
            expire_date=today + timedelta(days=1),
        )

        locked_cash = MarketOrder.objects.unsynced_order_balances(
            client.id, MarketOrder.SIDE_CHOICES.buy
        )
        assert locked_cash[open_buy.id] == open_buy.trade_value_estimate

    def test_unsettled_orders_quantity_remaining_buy_calculates_locked_cash(
        self, fee_fixtures
    ):

        security = SecurityFactory.create()
        client = CompanyClientFactory.create(
            client_group=ClientGroupFixtureFactory.create(
                index=2
            )  # Institutional client for easier fee calcs
        )
        today = timezone.now().date()

        open_buy = MarketOrderFactory.create(
            client=client,
            security=security,
            side=MarketOrder.SIDE_CHOICES.buy,
            order_id="abc",
            average_price=20.00,
            quantity_filled=20,
            expire_date=today + timedelta(days=1),
        )

        TransactionFactory.create(  # Some cash-related transaction
            account_id=client.account_id,
            trade_id=open_buy.order_id,
            symbol=Transaction.CASH_SYMBOL,
            quantity=1.00,
        )

        TransactionFactory.create(  # Some cash-related transaction
            account_id=client.account_id,
            trade_id=open_buy.order_id,
            symbol=Transaction.CASH_SYMBOL,
            quantity=2.00,
        )

        TransactionFactory.create(  # Some cash-related transaction
            account_id=client.account_id,
            trade_id=open_buy.order_id,
            symbol=Transaction.CASH_SYMBOL,
            quantity=2.00,
        )

        TransactionFactory.create(  # Security-related transaction
            account_id=client.account_id,
            trade_id=open_buy.order_id,
            symbol=security.symbol,
            quantity=20,
        )

        locked_cash = MarketOrder.objects.unsynced_order_balances(
            client.id, MarketOrder.SIDE_CHOICES.buy, cash=True
        )
        assert locked_cash[open_buy.id] == open_buy.trade_value_estimate - Decimal(5.00)
