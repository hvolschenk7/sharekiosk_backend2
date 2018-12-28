import logging

import dramatiq

from atrade_backend.market.models import Security, MarketData

logger = logging.getLogger(__name__)


FIX_MSG_SAVE_TIMEOUT = 300_000  # 5 minutes


@dramatiq.actor(time_limit=FIX_MSG_SAVE_TIMEOUT)
def save_security_definition(message):
    """
    Saves a security information from a Security Definition message to the database.

    :param message: A Security Definition FIX message (MsgType "d").
    """
    security = Security.from_message(message)
    security.save()


@dramatiq.actor(time_limit=FIX_MSG_SAVE_TIMEOUT)
def save_market_data_snapshot(message):
    """
    Saves historical market data for a Market Data Snapshot Full Refresh message to the database.

    :param message: A Market Data Snapshot Full Refresh FIX message (MsgType "W").
    """
    data = MarketData.from_message(message)
    data.save()

