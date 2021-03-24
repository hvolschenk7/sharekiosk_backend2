from decimal import Decimal
from unittest import mock

import pytest
from django.db import transaction
from dramatiq.results import ResultError
from django.conf import settings
from wtfix.conf import settings as wtfix_settings
from wtfix.core import encoders
from wtfix.protocol.contextlib import connection as wtfix_connection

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
    SecurityTradingStatusFactory,
)


@pytest.mark.django_db
def test_process_security_definition_messages_creates_db_instances(d_msg):
    security_id = str(d_msg.SecurityID)

    try:
        Security.objects.get(id=security_id).delete()
    except Security.DoesNotExist:
        # Ok
        pass

    wtfix_settings.REDIS_WTFIX.set(
        "dummy_msg_key", encoders.to_json(d_msg)
    )  # Simulate message stored in MessageStore

    settings.REDIS_TASK_QUEUE.rpush(
        "dummy_queue_key", "dummy_msg_key"
    )  # Simulate adding the message to the processing queue

    with mock.patch(
        "sharekiosk_backend.market.tasks._submit_historical_market_data_request",
        return_value=1,
    ):
        with mock.patch(
            "sharekiosk_backend.market.tasks._submit_market_data_request",
            return_value=1,
        ):
            tasks.process_security_definition_messages(
                "dummy_queue_key", wtfix_connection.name
            )

    assert Security.objects.filter(id=security_id).exists()


@pytest.mark.django_db
def test_process_security_definition_messages_failure_rolls_back_queue(d_msg):
    security_id = str(d_msg.SecurityID)

    try:
        Security.objects.get(id=security_id).delete()
    except Security.DoesNotExist:
        # Ok
        pass

    wtfix_settings.REDIS_WTFIX.set(
        "dummy_msg_key", encoders.to_json(d_msg)
    )  # Simulate message stored in MessageStore

    settings.REDIS_TASK_QUEUE.rpush(
        "dummy_queue_key", "dummy_msg_key"
    )  # Simulate adding the message to the processing queue

    with pytest.raises(ResultError):
        tasks.process_security_definition_messages(
            "dummy_queue_key", wtfix_connection.name
        )

    assert not Security.objects.filter(id=security_id).exists()

    assert (
        settings.REDIS_TASK_QUEUE.lindex("dummy_queue_key", 0).decode()
        == "dummy_msg_key"
    )


@pytest.mark.django_db
def test_process_security_trading_status_messages_creates_db_instances(sample_f_msg):
    security_id = str(sample_f_msg.SecurityID)

    SecurityFactory.create(
        id=security_id
    )  # Create the security instance that this status will be linked to.

    try:
        SecurityTradingStatus.objects.get(security__id=security_id).delete()
    except SecurityTradingStatus.DoesNotExist:
        # Ok
        pass

    wtfix_settings.REDIS_WTFIX.set(
        "dummy_msg_key", encoders.to_json(sample_f_msg)
    )  # Simulate message stored in MessageStore

    settings.REDIS_TASK_QUEUE.rpush(
        "dummy_queue_key", "dummy_msg_key"
    )  # Simulate adding the message to the processing queue

    tasks.process_security_trading_status_messages(
        "dummy_queue_key", wtfix_connection.name
    )
    assert SecurityTradingStatus.objects.filter(security__id=security_id).exists()


@pytest.mark.django_db(transaction=True)
def test_submit_new_single_order_does_not_submit_if_security_not_available_for_trading(
    user,
):
    trading_status = SecurityTradingStatusFactory.create(
        status=SecurityTradingStatus.TRADING_STATUS.closed
    )
    instruction = MarketOrderFactory.create(
        security=trading_status.security, status=MarketOrder.STATUS_CHOICES.pending
    )

    with pytest.raises(
        ResultError,
        match="Error submitting order '.*': Submission failed: Closed at .*",
    ):
        tasks.submit_new_single_order(instruction.id, user.broker_rep_id.registry_id)

    instruction.refresh_from_db()
    assert instruction.status == MarketOrder.STATUS_CHOICES.failed
    assert instruction.status_text.startswith("Submission failed: Closed at")


@pytest.mark.django_db(transaction=True)
def test_submit_order_cancel_request_does_not_submit_if_security_not_available_for_trading(
    user,
):
    trading_status = SecurityTradingStatusFactory.create(
        status=SecurityTradingStatus.TRADING_STATUS.closed
    )
    instruction = MarketOrderFactory.create(
        security=trading_status.security,
        status=MarketOrder.STATUS_CHOICES.request_cancel,
    )

    with pytest.raises(
        ResultError,
        match="Error cancelling order '.*': Cancellation failed: Closed at .*",
    ):
        tasks.submit_order_cancel_request(
            instruction.id, user.broker_rep_id.registry_id
        )

    instruction.refresh_from_db()
    assert instruction.status == MarketOrder.STATUS_CHOICES.failed
    assert instruction.status_text.startswith("Cancellation failed: Closed at")


@pytest.mark.django_db
@pytest.mark.asyncio
async def test_process_historical_market_data_messages_creates_db_instances(
    msg_parser_app, decoder_app, sample_w_historical_msg
):
    await msg_parser_app.initialize()

    security_id = str(sample_w_historical_msg.SecurityID)
    SecurityFactory.create(
        id=security_id
    )  # Create the security instance that this market data will be linked to.

    market_data = MarketData.objects.filter(security__id=security_id)
    market_data.all().delete()

    wtfix_settings.REDIS_WTFIX.set(
        "dummy_msg_key", encoders.to_json(sample_w_historical_msg)
    )  # Simulate message stored in MessageStore

    settings.REDIS_TASK_QUEUE.rpush(
        "dummy_queue_key", "dummy_msg_key"
    )  # Simulate adding the message to the processing queue

    tasks.process_historical_market_data_messages(
        "dummy_queue_key", wtfix_connection.name
    )
    assert market_data.all().count() == 46
    market_data.all().delete()


@pytest.mark.django_db(transaction=True)
def test_update_market_depth_new_creates_new_depth():
    security = SecurityFactory.create()
    market_data = MarketDataEntry.objects.filter(security_id=security.id)
    market_data.all().delete()

    fields = {
        "security": security,
        "entry_type": MarketDataEntry.TYPE_CHOICES.bid,
        "price": Decimal(1.23),
        "size": Decimal(100.00),
    }

    with transaction.atomic():
        for idx in range(3):
            fields["position_no"] = idx
            tasks._update_market_depth(
                MarketDataEntry.UPDATE_ACTION_CHOICES.new, fields
            )

    assert market_data.all().count() == 3
    market_data.all().delete()


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("position_no", range(4))
def test_update_market_depth_new_insert_entry(position_no):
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

    with transaction.atomic():
        tasks._update_market_depth(
            MarketDataEntry.UPDATE_ACTION_CHOICES.new, insert_field
        )

    assert MarketDataEntry.objects.filter(security_id=security.id).count() == 4
    assert MarketDataEntry.objects.get(
        security_id=security.id, position_no=position_no
    ).price == utils.round_decimal(insert_field["price"])


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("position_no", range(3))
def test_update_market_depth_delete_entry(position_no):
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

    with transaction.atomic():
        tasks._update_market_depth(
            MarketDataEntry.UPDATE_ACTION_CHOICES.delete, del_field
        )

    assert MarketDataEntry.objects.filter(security_id=security.id).count() == 2

    offset = 1 if position_no == 2 else 0

    assert MarketDataEntry.objects.get(
        security_id=security.id, position_no=position_no - offset
    ).price == utils.round_decimal(prices[position_no + 1 - 2 * offset])


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("position_no", range(3))
def test_update_market_depth_change_entry(position_no):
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

    with transaction.atomic():
        tasks._update_market_depth(
            MarketDataEntry.UPDATE_ACTION_CHOICES.change, change_field
        )

    assert MarketDataEntry.objects.filter(security_id=security.id).count() == 3
    assert MarketDataEntry.objects.get(
        security_id=security.id, position_no=position_no
    ).price == utils.round_decimal(Decimal(99.99))

    assert MarketDataEntry.objects.get(
        security_id=security.id, position_no=position_no
    ).size == utils.round_decimal(Decimal(1.23))


@pytest.mark.django_db
@pytest.mark.asyncio
async def test_process_market_data_messages_creates_db_instances(
    msg_parser_app, decoder_app, sample_w_snapshot_msg
):
    await msg_parser_app.initialize()

    security_id = str(sample_w_snapshot_msg.SecurityID)
    SecurityFactory.create(
        id=security_id
    )  # Create the security instance that this market data will be linked to.

    market_data = MarketDataEntry.objects.filter(security__id=security_id)
    market_data.all().delete()

    wtfix_settings.REDIS_WTFIX.set(
        "dummy_msg_key", encoders.to_json(sample_w_snapshot_msg)
    )  # Simulate message stored in MessageStore

    settings.REDIS_TASK_QUEUE.rpush(
        "dummy_queue_key", "dummy_msg_key"
    )  # Simulate adding the message to the processing queue

    tasks.process_market_data_messages("dummy_queue_key", wtfix_connection.name)

    assert market_data.all().count() == 10
    market_data.all().delete()


# @pytest.mark.asyncio
# async def test_submit_new_single_order():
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
