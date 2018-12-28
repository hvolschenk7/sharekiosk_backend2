import pytest
from wtfix.protocol.common import Tag


class TestMarketDataServerApp:
    @pytest.mark.skip("Redo with data from staging server")
    @pytest.mark.asyncio
    async def test_on_market_data_snapshot_full_refresh_groups(
        self, unsync_event_loop, decoder_app, msg_parser_app, raw_w_msg
    ):

        await msg_parser_app.initialize()

        rm = decoder_app.on_receive(
            raw_w_msg
        )  # Pre-process message as would be the case in normal pipeline

        rm = msg_parser_app.on_receive(rm)
        assert rm[Tag.NoMDEntries].size == 3500
