from decimal import Decimal
from unittest import mock

import pytest
import redis
from dramatiq.results import ResultError
from django.conf import settings
from wtfix.conf import settings as wtfix_settings
from wtfix.core import encoders
from wtfix.protocol.contextlib import connection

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


def test_process_security_definition_messages_creates_db_instances(d_msg):
    with mock.patch(
        "sharekiosk_backend.market.tasks._submit_historical_market_data_request",
        return_value=1,
    ):
        with mock.patch(
            "sharekiosk_backend.market.tasks._submit_market_data_request",
            return_value=1,
        ):
            try:
                Security.objects.get(id=str(d_msg.SecurityID))
            except Security.DoesNotExist:
                redis_task_queue = redis.Redis.from_url(settings.REDIS_TASK_QUEUE_URI)
                redis_wtfix = redis.Redis.from_url(wtfix_settings.REDIS_WTFIX_URI)

                redis_wtfix.set(
                    "dummy_msg_key", encoders.to_json(d_msg)
                )  # Simulate message stored in MessageStore

                redis_task_queue.rpush(
                    "dummy_queue_key", "dummy_msg_key"
                )  # Simulate adding the message to the processing queue

                tasks.process_security_definition_messages(
                    "dummy_queue_key", connection.name
                )
                security_id = Security.objects.values_list("id", flat=True).get(
                    id=str(d_msg.SecurityID)
                )

                assert security_id == d_msg.SecurityID

                return

            assert False  # Should not reach here.


def test_process_security_definition_messages_failure_rolls_back_queue(d_msg):
    with pytest.raises(ResultError):
        try:
            Security.objects.get(id=str(d_msg.SecurityID))
        except Security.DoesNotExist:
            redis_task_queue = redis.Redis.from_url(settings.REDIS_TASK_QUEUE_URI)
            redis_wtfix = redis.Redis.from_url(wtfix_settings.REDIS_WTFIX_URI)

            redis_wtfix.set(
                "dummy_msg_key", encoders.to_json(d_msg)
            )  # Simulate message stored in MessageStore

            redis_task_queue.rpush(
                "dummy_queue_key", "dummy_msg_key"
            )  # Simulate adding the message to the processing queue

            tasks.process_security_definition_messages(
                "dummy_queue_key", connection.name
            )

            assert not Security.objects.filter(id=str(d_msg.SecurityID)).exists()

    assert redis_task_queue.lindex("dummy_queue_key", 0).decode() == "dummy_msg_key"


def test_process_security_trading_status_messages_creates_db_instances(sample_f_msg):
    security_id = str(sample_f_msg.SecurityID)

    SecurityFactory(
        id=security_id
    ).save()  # Create the security instance that this status will be linked to.

    try:
        SecurityTradingStatus.objects.get(security__id=security_id)
    except SecurityTradingStatus.DoesNotExist:
        redis_task_queue = redis.Redis.from_url(settings.REDIS_TASK_QUEUE_URI)
        redis_wtfix = redis.Redis.from_url(wtfix_settings.REDIS_WTFIX_URI)

        redis_wtfix.set(
            "dummy_msg_key", encoders.to_json(sample_f_msg)
        )  # Simulate message stored in MessageStore

        redis_task_queue.rpush(
            "dummy_queue_key", "dummy_msg_key"
        )  # Simulate adding the message to the processing queue

        tasks.process_security_trading_status_messages(
            "dummy_queue_key", connection.name
        )
        status = SecurityTradingStatus.objects.get(security__id=security_id)

        assert status.security.id == security_id

        return

    assert False  # Should not reach here.


@pytest.mark.asyncio
async def test_process_historical_market_data_messages_creates_db_instances(
    msg_parser_app, decoder_app, sample_w_historical_msg
):
    await msg_parser_app.initialize()

    security_id = str(sample_w_historical_msg.SecurityID)
    SecurityFactory(
        id=security_id
    ).save()  # Create the security instance that this market data will be linked to.

    try:
        MarketData.objects.get(security__id=security_id)
    except MarketData.DoesNotExist:
        redis_task_queue = redis.Redis.from_url(settings.REDIS_TASK_QUEUE_URI)
        redis_wtfix = redis.Redis.from_url(wtfix_settings.REDIS_WTFIX_URI)

        redis_wtfix.set(
            "dummy_msg_key", encoders.to_json(sample_w_historical_msg)
        )  # Simulate message stored in MessageStore

        redis_task_queue.rpush(
            "dummy_queue_key", "dummy_msg_key"
        )  # Simulate adding the message to the processing queue

        tasks.process_historical_market_data_messages(
            "dummy_queue_key", connection.name
        )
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

    assert MarketDataEntry.objects.count() == 3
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

    assert MarketDataEntry.objects.count() == 4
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

    assert MarketDataEntry.objects.count() == 2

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

    assert MarketDataEntry.objects.count() == 3
    assert MarketDataEntry.objects.get(
        position_no=position_no
    ).price == utils.round_decimal(Decimal(99.99))
    assert MarketDataEntry.objects.get(
        position_no=position_no
    ).size == utils.round_decimal(Decimal(1.23))

    MarketDataEntry.objects.all().delete()


@pytest.mark.asyncio
async def test_process_market_data_messages_creates_db_instances(
    msg_parser_app, decoder_app, sample_w_snapshot_msg
):
    await msg_parser_app.initialize()

    security_id = str(sample_w_snapshot_msg.SecurityID)
    SecurityFactory(
        id=security_id
    ).save()  # Create the security instance that this market data will be linked to.

    try:
        MarketDataEntry.objects.get(security__id=security_id)
    except MarketDataEntry.DoesNotExist:
        redis_task_queue = redis.Redis.from_url(settings.REDIS_TASK_QUEUE_URI)
        redis_wtfix = redis.Redis.from_url(wtfix_settings.REDIS_WTFIX_URI)

        redis_wtfix.set(
            "dummy_msg_key", encoders.to_json(sample_w_snapshot_msg)
        )  # Simulate message stored in MessageStore

        redis_task_queue.rpush(
            "dummy_queue_key", "dummy_msg_key"
        )  # Simulate adding the message to the processing queue

        tasks.process_market_data_messages("dummy_queue_key", connection.name)
        data = MarketDataEntry.objects.filter(security__id=security_id)

        assert data.count() == 10

        return

    assert False  # Should not reach here.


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
