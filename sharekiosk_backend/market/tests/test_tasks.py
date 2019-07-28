from decimal import Decimal
from unittest import mock

import pytest
import redis
from django.conf import settings as django_settings
from wtfix.conf import settings as wtfix_settings
from wtfix.core import encoders

from sharekiosk_backend.auth.factories import GroupFactory
from sharekiosk_backend.auth.utils import (
    AUTHORISED_REPRESENTATIVES_GROUP,
    TRADERS_GROUP,
)
from sharekiosk_backend.clients.models import MarketOrder
from sharekiosk_backend.clients.tests.factories import MarketOrderFactory
from sharekiosk_backend.core import utils
from sharekiosk_backend.market.models import (
    Security,
    MarketData,
    SecurityTradingStatus,
    MarketDataEntry,
)
from sharekiosk_backend.market import tasks
from sharekiosk_backend.market.tests.factories import (
    SecurityFactory,
    MarketDataEntryFactory,
)


def test_save_security_definitions(d_msg):
    try:
        Security.objects.get(id=str(d_msg.SecurityID))
    except Security.DoesNotExist:
        redis_ = redis.Redis.from_url(wtfix_settings.REDIS_URI)
        redis_.set(
            "dummy_key", encoders.to_json(d_msg)
        )  # Simulate message stored in MessageStore

        tasks.save_security_definitions("dummy_key")
        security_id = Security.objects.values_list("id", flat=True).get(
            id=str(d_msg.SecurityID)
        )

        assert security_id == d_msg.SecurityID

        return

    assert False  # Should not reach here.


def test_save_security_trading_status(sample_f_msg):
    security_id = str(sample_f_msg.SecurityID)

    SecurityFactory(
        id=security_id
    ).save()  # Create the security instance that this status will be linked to.

    try:
        SecurityTradingStatus.objects.get(security__id=security_id)
    except SecurityTradingStatus.DoesNotExist:
        redis_ = redis.Redis.from_url(wtfix_settings.REDIS_URI)
        redis_.set(
            "dummy_key", encoders.to_json(sample_f_msg)
        )  # Simulate message stored in MessageStore

        tasks.save_security_trading_status("dummy_key")
        status = SecurityTradingStatus.objects.get(security__id=security_id)

        assert status.security.id == security_id

        return

    assert False  # Should not reach here.


@pytest.mark.asyncio
async def test_save_market_data_history(
    unsync_event_loop, msg_parser_app, decoder_app, sample_w_historical_msg
):
    await msg_parser_app.initialize()

    security_id = str(sample_w_historical_msg.SecurityID)
    SecurityFactory(
        id=security_id
    ).save()  # Create the security instance that this market data will be linked to.

    try:
        MarketData.objects.get(security__id=security_id)
    except MarketData.DoesNotExist:
        redis_ = redis.Redis.from_url(wtfix_settings.REDIS_URI)
        redis_.set(
            "dummy_key", encoders.to_json(sample_w_historical_msg)
        )  # Simulate message stored in MessageStore

        tasks.save_market_data_history("dummy_key")
        data = MarketData.objects.filter(security__id=security_id)

        assert data.count() == 46

        return

    assert False  # Should not reach here.


def test_update_market_depth_new_creates_new_depth():
    MarketDataEntry.objects.all().delete()
    security = SecurityFactory.create()

    fields = {
        "security": security,
        "entry_type": MarketDataEntry.TYPE_CHOICES.bid,
        "price": Decimal(1.23),
        "size": Decimal(100.00),
    }

    for idx in range(3):
        fields["position_no"] = idx
        tasks._update_market_depth(MarketDataEntry.UPDATE_ACTION_CHOICES.new, fields)

    assert MarketDataEntry.objects.all().count() == 3
    MarketDataEntry.objects.all().delete()


@pytest.mark.parametrize("position_no", range(4))
def test_update_market_depth_new_insert_entry(position_no):
    MarketDataEntry.objects.all().delete()
    security = SecurityFactory.create()

    for idx in range(3):
        MarketDataEntryFactory.create(
            security=security,
            entry_type=MarketDataEntry.TYPE_CHOICES.bid,
            position_no=idx,
            price=utils.round_decimal(Decimal(1.23)),
            size=Decimal(100.00),
        )

    insert_field = {
        "security": security,
        "entry_type": MarketDataEntry.TYPE_CHOICES.bid,
        "position_no": position_no,
        "price": utils.round_decimal(Decimal(99.99)),
        "size": Decimal(100.00),
    }

    tasks._update_market_depth(MarketDataEntry.UPDATE_ACTION_CHOICES.new, insert_field)

    assert MarketDataEntry.objects.all().count() == 4
    assert MarketDataEntry.objects.get(
        position_no=position_no
    ).price == utils.round_decimal(insert_field["price"])

    MarketDataEntry.objects.all().delete()


@pytest.mark.parametrize("position_no", range(3))
def test_update_market_depth_delete_entry(position_no):
    MarketDataEntry.objects.all().delete()
    security = SecurityFactory.create()

    prices = [utils.round_decimal(Decimal(idx * 100)) for idx in [3, 2, 1]]

    for idx in range(3):
        MarketDataEntryFactory.create(
            security=security,
            entry_type=MarketDataEntry.TYPE_CHOICES.bid,
            position_no=idx,
            price=prices[idx],
            size=Decimal(100.00),
        )

    del_field = {
        "security": security,
        "entry_type": MarketDataEntry.TYPE_CHOICES.bid,
        "position_no": position_no,
    }

    tasks._update_market_depth(MarketDataEntry.UPDATE_ACTION_CHOICES.delete, del_field)

    assert MarketDataEntry.objects.all().count() == 2

    offset = 1 if position_no == 2 else 0

    assert MarketDataEntry.objects.get(
        position_no=position_no - offset
    ).price == utils.round_decimal(prices[position_no + 1 - 2 * offset])

    MarketDataEntry.objects.all().delete()


@pytest.mark.parametrize("position_no", range(3))
def test_update_market_depth_change_entry(position_no):
    MarketDataEntry.objects.all().delete()
    security = SecurityFactory.create()

    for idx in range(3):
        MarketDataEntryFactory.create(
            security=security,
            entry_type=MarketDataEntry.TYPE_CHOICES.bid,
            position_no=idx,
            price=utils.round_decimal(Decimal(100 - idx)),
            size=Decimal(100.00),
        )

    change_field = {
        "security": security,
        "entry_type": MarketDataEntry.TYPE_CHOICES.bid,
        "position_no": position_no,
        "price": utils.round_decimal(Decimal(99.99)),
        "size": utils.round_decimal(Decimal(1.23)),
    }

    tasks._update_market_depth(
        MarketDataEntry.UPDATE_ACTION_CHOICES.change, change_field
    )

    assert MarketDataEntry.objects.all().count() == 3
    assert MarketDataEntry.objects.get(
        position_no=position_no
    ).price == utils.round_decimal(Decimal(99.99))
    assert MarketDataEntry.objects.get(
        position_no=position_no
    ).size == utils.round_decimal(Decimal(1.23))

    MarketDataEntry.objects.all().delete()


@pytest.mark.asyncio
async def test_save_market_data_snapshot(
    unsync_event_loop, msg_parser_app, decoder_app, sample_w_snapshot_msg
):
    await msg_parser_app.initialize()

    security_id = str(sample_w_snapshot_msg.SecurityID)
    SecurityFactory(
        id=security_id
    ).save()  # Create the security instance that this market data will be linked to.

    try:
        MarketDataEntry.objects.get(security__id=security_id)
    except MarketDataEntry.DoesNotExist:
        redis_ = redis.Redis.from_url(wtfix_settings.REDIS_URI)
        redis_.set(
            "dummy_key", encoders.to_json(sample_w_snapshot_msg)
        )  # Simulate message stored in MessageStore

        tasks.save_market_data_snapshot("dummy_key")
        data = MarketDataEntry.objects.filter(security__id=security_id)

        assert data.count() == 10

        return

    assert False  # Should not reach here.


# @pytest.mark.asyncio
# async def test_submit_new_single_order(unsync_event_loop):
#     order = MarketOrderFactory.create(status=MarketOrder.STATUS_CHOICES.pending)
#     broker_rep_id = RepresentativeIDFactory.build()
#
#     with mock.patch("requests.post") as mock_post:
#         mock_response = mock.MagicMock(Response)
# noqa         mock_response.content = mock.PropertyMock(return_value=json.dumps(JsonResultResponse(True, "", {})).encode())()
#
#         mock_post.return_value = mock_response
#
#         tasks.submit_new_single_order(order.id, broker_rep_id)


def test_auto_approve_no_thresholds_configured_always_submits(
    fee_fixtures, transactional_db, broker, worker
):
    with mock.patch(
        "sharekiosk_backend.clients.models.MarketOrder.submit"
    ) as mock_submit:
        broker.join(tasks.check_auto_approve.queue_name)

        django_settings.AUTO_APPROVE_PRICE_THRESHOLD = -1
        django_settings.AUTO_APPROVE_VALUE_THRESHOLD = -1

        MarketOrderFactory.create(status=MarketOrder.STATUS_CHOICES.booked)
        worker.join()

        assert mock_submit.call_count == 1


def test_auto_approve_no_ref_price_available_is_a_noop(
    fee_fixtures, transactional_db, broker, worker
):
    with mock.patch(
        "sharekiosk_backend.clients.models.MarketOrder.submit"
    ) as mock_submit:
        broker.join(tasks.check_auto_approve.queue_name)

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


def test_auto_approve_no_last_trade_falls_back_to_using_ref_price(
    fee_fixtures, transactional_db, broker, worker
):
    with mock.patch(
        "sharekiosk_backend.clients.models.MarketOrder.submit"
    ) as mock_submit:
        broker.join(tasks.check_auto_approve.queue_name)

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
def test_auto_approve_order_within_threshold_of_last_trade_submits_order(
    side_choice, transactional_db, broker, worker
):
    with mock.patch(
        "sharekiosk_backend.clients.models.MarketOrder.submit"
    ) as mock_submit:
        broker.join(tasks.check_auto_approve.queue_name)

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
def test_auto_approve_order_outside_threshold_of_last_trade_does_not_submit_order(
    side_choice, transactional_db, broker, worker
):
    with mock.patch(
        "sharekiosk_backend.clients.models.MarketOrder.submit"
    ) as mock_submit:
        broker.join(tasks.check_auto_approve.queue_name)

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
def test_auto_approve_order_within_value_threshold_submits_order(
    side_choice, fee_fixtures, transactional_db, broker, worker
):
    with mock.patch(
        "sharekiosk_backend.clients.models.MarketOrder.submit"
    ) as mock_submit:
        broker.join(tasks.check_auto_approve.queue_name)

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
def test_auto_approve_order_above_value_threshold_does_not_submit_order(
    side_choice, fee_fixtures, transactional_db, broker, worker
):
    with mock.patch(
        "sharekiosk_backend.clients.models.MarketOrder.submit"
    ) as mock_submit:
        broker.join(tasks.check_auto_approve.queue_name)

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
