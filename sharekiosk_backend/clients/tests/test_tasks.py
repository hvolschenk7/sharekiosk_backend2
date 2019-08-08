from decimal import Decimal
from unittest import mock

import pytest
from django.conf import settings as django_settings

from sharekiosk_backend.auth.factories import GroupFactory
from sharekiosk_backend.auth.utils import (
    AUTHORISED_REPRESENTATIVES_GROUP,
    TRADERS_GROUP,
)
from sharekiosk_backend.clients.models import MarketOrder
from sharekiosk_backend.clients.tests.factories import MarketOrderFactory
from sharekiosk_backend.market.models import MarketDataEntry
from sharekiosk_backend.clients import tasks
from sharekiosk_backend.market.tests.factories import (
    SecurityFactory,
    MarketDataEntryFactory,
)


@pytest.mark.skip(
    "Cannot figure out how to run these along with 'on_commit' callback. Uncomment relevant section in"
    " MarketOrder.save() for testing purposes."
)
def test_auto_approve_no_thresholds_configured_always_submits(
    fee_fixtures, transactional_db, broker, worker
):
    with mock.patch(
        "sharekiosk_backend.clients.models.MarketOrder.submit"
    ) as mock_submit:
        broker.join(tasks.check_auto_approve.queue_name)
        broker.join(tasks.send_contract_note.queue_name)

        django_settings.AUTO_APPROVE_PRICE_THRESHOLD = -1
        django_settings.AUTO_APPROVE_VALUE_THRESHOLD = -1

        MarketOrderFactory.create(status=MarketOrder.STATUS_CHOICES.booked)
        worker.join()

        assert mock_submit.call_count == 1


@pytest.mark.skip(
    "Cannot figure out how to run these along with 'on_commit' callback. Uncomment relevant section in"
    " MarketOrder.save() for testing purposes."
)
def test_auto_approve_no_ref_price_available_is_a_noop(
    fee_fixtures, transactional_db, broker, worker
):
    with mock.patch(
        "sharekiosk_backend.clients.models.MarketOrder.submit"
    ) as mock_submit:
        broker.join(tasks.check_auto_approve.queue_name)
        broker.join(tasks.send_contract_note.queue_name)

        GroupFactory.create(name=AUTHORISED_REPRESENTATIVES_GROUP)
        GroupFactory.create(name=TRADERS_GROUP)

        django_settings.AUTO_APPROVE_VALUE_THRESHOLD = (
            -1
        )  # Ignore order value to narrow scope of test to price variance

        security = SecurityFactory.create(reference_price=None)
        MarketOrderFactory.create(
            security=security, status=MarketOrder.STATUS_CHOICES.booked
        )
        worker.join()

        assert mock_submit.call_count == 0


@pytest.mark.skip(
    "Cannot figure out how to run these along with 'on_commit' callback. Uncomment relevant section in"
    " MarketOrder.save() for testing purposes."
)
def test_auto_approve_no_last_trade_falls_back_to_using_ref_price(
    fee_fixtures, transactional_db, broker, worker
):
    with mock.patch(
        "sharekiosk_backend.clients.models.MarketOrder.submit"
    ) as mock_submit:
        broker.join(tasks.check_auto_approve.queue_name)
        broker.join(tasks.send_contract_note.queue_name)

        django_settings.AUTO_APPROVE_VALUE_THRESHOLD = (
            -1
        )  # Ignore order value to narrow scope of test to price variance

        security = SecurityFactory.create(reference_price=Decimal(100))

        MarketOrderFactory.create(
            security=security,
            price=Decimal(1.00),
            status=MarketOrder.STATUS_CHOICES.booked,
        )
        worker.join()

        assert mock_submit.call_count == 1


@pytest.mark.parametrize(
    "side_choice", [choice[0] for choice in MarketOrder.SIDE_CHOICES]
)
@pytest.mark.skip(
    "Cannot figure out how to run these along with 'on_commit' callback. Uncomment relevant section in"
    " MarketOrder.save() for testing purposes."
)
def test_auto_approve_order_within_threshold_of_last_trade_submits_order(
    side_choice, transactional_db, broker, worker
):
    with mock.patch(
        "sharekiosk_backend.clients.models.MarketOrder.submit"
    ) as mock_submit:
        broker.join(tasks.check_auto_approve.queue_name)
        broker.join(tasks.send_contract_note.queue_name)

        django_settings.AUTO_APPROVE_PRICE_THRESHOLD = 0.05
        django_settings.AUTO_APPROVE_VALUE_THRESHOLD = (
            -1
        )  # Ignore order value to narrow scope of test to price variance

        security = SecurityFactory.create(reference_price=None)

        MarketDataEntryFactory.create(
            security=security,
            entry_type=MarketDataEntry.TYPE_CHOICES.trade,
            price=Decimal(100),
            size=Decimal(100),
        )  # Previous trade.

        MarketOrderFactory.create(
            security=security,
            side=side_choice,
            price=Decimal(1.05),
            status=MarketOrder.STATUS_CHOICES.booked,
        )

        worker.join()

        assert mock_submit.call_count == 1


@pytest.mark.parametrize(
    "side_choice", [choice[0] for choice in MarketOrder.SIDE_CHOICES]
)
@pytest.mark.skip(
    "Cannot figure out how to run these along with 'on_commit' callback. Uncomment relevant section in"
    " MarketOrder.save() for testing purposes."
)
def test_auto_approve_order_outside_threshold_of_last_trade_does_not_submit_order(
    side_choice, transactional_db, broker, worker
):
    with mock.patch(
        "sharekiosk_backend.clients.models.MarketOrder.submit"
    ) as mock_submit:
        broker.join(tasks.check_auto_approve.queue_name)
        broker.join(tasks.send_contract_note.queue_name)

        GroupFactory.create(name=AUTHORISED_REPRESENTATIVES_GROUP)
        GroupFactory.create(name=TRADERS_GROUP)

        django_settings.AUTO_APPROVE_PRICE_THRESHOLD = 0.05
        django_settings.AUTO_APPROVE_VALUE_THRESHOLD = (
            -1
        )  # Ignore order value to narrow scope of test to price variance

        security = SecurityFactory.create(reference_price=None)

        MarketDataEntryFactory.create(
            security=security,
            entry_type=MarketDataEntry.TYPE_CHOICES.trade,
            price=Decimal(100),
            size=Decimal(100),
        )  # Previous trade.

        MarketOrderFactory.create(
            security=security,
            side=side_choice,
            price=Decimal(1.06),
            status=MarketOrder.STATUS_CHOICES.booked,
        )
        worker.join()

        assert mock_submit.call_count == 0


@pytest.mark.parametrize(
    "side_choice", [choice[0] for choice in MarketOrder.SIDE_CHOICES]
)
@pytest.mark.skip(
    "Cannot figure out how to run these along with 'on_commit' callback. Uncomment relevant section in"
    " MarketOrder.save() for testing purposes."
)
def test_auto_approve_order_within_value_threshold_submits_order(
    side_choice, fee_fixtures, transactional_db, broker, worker
):
    with mock.patch(
        "sharekiosk_backend.clients.models.MarketOrder.submit"
    ) as mock_submit:
        broker.join(tasks.check_auto_approve.queue_name)
        broker.join(tasks.send_contract_note.queue_name)

        django_settings.AUTO_APPROVE_PRICE_THRESHOLD = (
            -1
        )  # Ignore price variance to narrow scope of test to order value
        django_settings.AUTO_APPROVE_VALUE_THRESHOLD = 50_000

        MarketOrderFactory.create(
            side=side_choice,
            quantity=Decimal(10_000),
            price=Decimal(1.00),
            status=MarketOrder.STATUS_CHOICES.booked,
        )
        worker.join()

        assert mock_submit.call_count == 1


@pytest.mark.parametrize(
    "side_choice", [choice[0] for choice in MarketOrder.SIDE_CHOICES]
)
@pytest.mark.skip(
    "Cannot figure out how to run these along with 'on_commit' callback. Uncomment relevant section in"
    " MarketOrder.save() for testing purposes."
)
def test_auto_approve_order_above_value_threshold_does_not_submit_order(
    side_choice, fee_fixtures, transactional_db, broker, worker
):
    with mock.patch(
        "sharekiosk_backend.clients.models.MarketOrder.submit"
    ) as mock_submit:
        broker.join(tasks.check_auto_approve.queue_name)
        broker.join(tasks.send_contract_note.queue_name)

        GroupFactory.create(name=AUTHORISED_REPRESENTATIVES_GROUP)
        GroupFactory.create(name=TRADERS_GROUP)

        django_settings.AUTO_APPROVE_PRICE_THRESHOLD = (
            -1
        )  # Ignore price variance to narrow scope of test to order value
        django_settings.AUTO_APPROVE_VALUE_THRESHOLD = 50_000

        MarketOrderFactory.create(
            side=side_choice,
            quantity=Decimal(100_000),
            price=Decimal(1.00),
            status=MarketOrder.STATUS_CHOICES.booked,
        )
        worker.join()

        assert mock_submit.call_count == 0
