import logging

import dramatiq
from django.core.exceptions import ValidationError

from atrade_backend.market.models import Security, MarketData, SecurityTradingStatus

logger = logging.getLogger(__name__)


FIX_MSG_SAVE_TIMEOUT = 300_000  # 5 minutes


@dramatiq.actor(time_limit=FIX_MSG_SAVE_TIMEOUT)
def save_security_definition(message):
    """
    Saves a security information from a Security Definition message to the database.

    :param message: A Security Definition FIX message (MsgType "d").
    """
    fields = Security.get_field_values_from_message(message)
    try:
        Security.objects.update_or_create(id=message.SecurityID.as_str, defaults=fields)
    except ValidationError as e:
        logger.error(f"Error trying to save security definition using fields {fields}: {e}.")


@dramatiq.actor(time_limit=FIX_MSG_SAVE_TIMEOUT)
def save_security_trading_status(message):
    fields = SecurityTradingStatus.get_field_values_from_message(message)
    try:
        SecurityTradingStatus.objects.update_or_create(security__id=message.SecurityID.as_str, defaults=fields)
    except ValidationError as e:
        logger.error(f"Error trying to save security trading status using fields {fields}: {e}.")


@dramatiq.actor(time_limit=FIX_MSG_SAVE_TIMEOUT)
def save_market_data_snapshot(message):
    """
    Saves historical market data for a Market Data Snapshot Full Refresh message to the database.

    :param message: A Market Data Snapshot Full Refresh FIX message (MsgType "W").
    """
    security = Security.objects.get(id=message.SecurityID.as_str)
    try:
        for fields in MarketData.get_field_values_from_message(message):
            try:
                if fields.get("opening_price", None) is None or fields.get("closing_price", None) is None:
                    logger.warning(f"Not saving market data for {security} on {fields['date']} "
                                   "- price information incomplete.")
                    continue

                MarketData.objects.update_or_create(security=security, date=fields["date"], defaults=fields)
            except ValidationError as e:
                logger.error(f"Error trying to save market data using fields {fields}: {e}.")
    except Exception as ex:
        # TODO: Remove this error logging once root cause of dramatiq encoding errors have been found
        logger.exception(f"### ERROR ###: {message}.")
