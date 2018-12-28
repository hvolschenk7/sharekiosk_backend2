import pytest

from atrade_backend.market.models import Security, MarketData
from atrade_backend.market import tasks


def test_save_security_definition(security_definition_message):
    try:
        Security.objects.get(id=security_definition_message.SecurityID.as_str)
    except Security.DoesNotExist:

        tasks.save_security_definition(security_definition_message)
        security = Security.objects.get(id=security_definition_message.SecurityID.as_str)

        assert security.id == security_definition_message.SecurityID

        return

    assert False  # Should not reach here.


@pytest.mark.skip("TODO")
@pytest.mark.asyncio
async def test_save_market_data(unsync_event_loop, msg_parser_app, decoder_app, raw_w_msg):
    await msg_parser_app.initialize()

    rm = decoder_app.on_receive(
        raw_w_msg
    )  # Pre-process message as would be the case in normal pipeline

    market_data_snapshot_message = msg_parser_app.on_receive(rm)

    tasks.save_market_data_snapshot(market_data_snapshot_message)

    data = MarketData.objects.get(security__id=market_data_snapshot_message.SecurityID.as_str)

    pass
