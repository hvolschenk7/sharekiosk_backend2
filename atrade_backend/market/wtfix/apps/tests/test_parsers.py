import pytest
from wtfix.message.message import OptimizedGenericMessage
from wtfix.protocol.common import Tag


class TestFourAXMessageParserApp:
    @pytest.mark.asyncio
    async def test_parse_security_definition(
        self, unsync_event_loop, decoder_app, msg_parser_app, raw_d_msg
    ):
        await msg_parser_app.initialize()

        rm = decoder_app.on_receive(
            raw_d_msg
        )  # Pre-process message as would be the case in normal pipeline

        msg = msg_parser_app.on_receive(rm)
        assert isinstance(msg, OptimizedGenericMessage)

        # Test getting groups does not raise exceptions:
        assert msg.get_group(Tag.NoSecurityAltID)
        assert msg.get_group(Tag.NoEvents)
        assert msg.get_group(Tag.DerivativeSymbolSfx)

    @pytest.mark.asyncio
    async def test_parse_market_data_snapshot_full_refresh(
        self, unsync_event_loop, decoder_app, msg_parser_app, raw_w_msg
    ):
        await msg_parser_app.initialize()

        rm = decoder_app.on_receive(
            raw_w_msg
        )  # Pre-process message as would be the case in normal pipeline

        msg = msg_parser_app.on_receive(rm)
        assert isinstance(msg, OptimizedGenericMessage)

        # Test getting groups does not raise exceptions:
        entries = msg.get_group(Tag.NoMDEntries)
        assert entries.size == 483
        assert len(entries.instances) == 483
