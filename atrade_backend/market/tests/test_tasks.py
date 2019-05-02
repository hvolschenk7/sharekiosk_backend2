import pytest
import redis
from wtfix.conf import settings
from wtfix.core import encoders

from atrade_backend.market.models import (
    Security,
    MarketData,
    SecurityTradingStatus,
    MarketDataEntry,
)
from atrade_backend.market import tasks
from atrade_backend.market.tests.factories import SecurityFactory


def test_save_security_definitions(d_msg):
    try:
        Security.objects.get(id=str(d_msg.SecurityID))
    except Security.DoesNotExist:
        redis_ = redis.Redis.from_url(settings.REDIS_URI)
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
        redis_ = redis.Redis.from_url(settings.REDIS_URI)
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
        redis_ = redis.Redis.from_url(settings.REDIS_URI)
        redis_.set(
            "dummy_key", encoders.to_json(sample_w_historical_msg)
        )  # Simulate message stored in MessageStore

        tasks.save_market_data_history("dummy_key")
        data = MarketData.objects.filter(security__id=security_id)

        assert data.count() == 46

        return

    assert False  # Should not reach here.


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
        redis_ = redis.Redis.from_url(settings.REDIS_URI)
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
