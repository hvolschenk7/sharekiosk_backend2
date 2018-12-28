from unittest.mock import MagicMock

import pytest
from wtfix.apps.wire import DecoderApp
from wtfix.pipeline import BasePipeline

from atrade_backend.market.wtfix.apps.parsers import FourAXMessageParserApp


@pytest.fixture
def decoder_app():
    return DecoderApp(MagicMock(BasePipeline))


@pytest.fixture
def msg_parser_app():
    return FourAXMessageParserApp(MagicMock(BasePipeline))
