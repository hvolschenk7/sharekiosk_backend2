from datetime import timedelta

import pytest
from django.utils import timezone

from sharekiosk_backend.market.tests.factories import SecurityFactory
from ...clients.models import Client, DocumentType, MarketOrder
from ...clients.tests.factories import (
    IndividualClientFactory,
    CompanyClientFactory,
    TrustClientFactory,
    DocumentTypeFactory,
    IndividualFactory,
    MarketOrderFactory,
)
from ...registry.tests.factories import PositionFactory, AccountFactory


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
    def test_booked_returns_correct_instances(self, fee_fixtures):
        MarketOrderFactory.create_batch(2, status=MarketOrder.STATUS_CHOICES.booked)
        MarketOrderFactory.create_batch(3, status=MarketOrder.STATUS_CHOICES.pending)

        assert len(MarketOrder.objects.booked()) == 2

    def test_pending_returns_correct_instances(self, fee_fixtures):
        MarketOrderFactory.create_batch(2, status=MarketOrder.STATUS_CHOICES.pending)
        MarketOrderFactory.create_batch(3, status=MarketOrder.STATUS_CHOICES.submitted)

        assert len(MarketOrder.objects.pending()) == 2

    def test_in_processing_returns_correct_instances(self, fee_fixtures):
        MarketOrderFactory.create_batch(2, status=MarketOrder.STATUS_CHOICES.pending)
        MarketOrderFactory.create_batch(3, status=MarketOrder.STATUS_CHOICES.submitted)

        assert len(MarketOrder.objects.in_processing()) == 5

    @pytest.mark.django_db
    def test_touched_orders(self, fee_fixtures, request):

        now = timezone.now()
        security = SecurityFactory.create()
        account = AccountFactory.create()

        # Simulate holdings having been pulled a short while ago
        position = PositionFactory.create(
            account=account,
            symbol=security.symbol,
            last_update_time=now - timedelta(minutes=5),
        )

        old_buy = MarketOrderFactory.create(  # Old buy
            account=account,
            security=security,
            side=MarketOrder.SIDE_CHOICES.buy,
            order_id="123",
            average_price=10.00,
            quantity_filled=10,
            expire_date=now - timedelta(days=1),
            transact_time=now - timedelta(days=1),
        )

        open_buy = MarketOrderFactory.create(
            account=account,
            security=security,
            side=MarketOrder.SIDE_CHOICES.buy,
            order_id="abc",
            average_price=20.00,
            quantity_filled=20,
            expire_date=now + timedelta(days=1),
            transact_time=now,
        )

        open_sell = MarketOrderFactory.create(
            account=account,
            security=security,
            side=MarketOrder.SIDE_CHOICES.sell,
            order_id="abc",
            average_price=20.00,
            quantity_filled=20,
            expire_date=now + timedelta(days=1),
            transact_time=now,
        )

        open_buys = MarketOrder.objects.touched_since_previous_sync(
            account_id=account.id, side=MarketOrder.SIDE_CHOICES.buy
        )

        assert len(open_buys) == 1
        assert open_buys[0] == open_buy

        open_sells = MarketOrder.objects.touched_since_previous_sync(
            account_id=account.id, side=MarketOrder.SIDE_CHOICES.sell
        )

        assert len(open_sells) == 1
        assert open_sells[0] == open_sell

        for instance in [old_buy, open_buy, open_sell, position]:
            request.addfinalizer(instance.delete)
