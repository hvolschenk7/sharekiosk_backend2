import uuid
from datetime import datetime, date

from wtfix.conf import settings as wtfix_settings
from wtfix.message.collections import Group
from wtfix.message.message import generic_message_factory, FIXMessage
from wtfix.protocol.common import Tag, MsgType


def security_definition_request_message_factory(
    symbol: str = "^.*$", req_id: str = None
) -> FIXMessage:
    if req_id is None:
        req_id = uuid.uuid4().hex

    request_msg = generic_message_factory(
        (Tag.MsgType, MsgType.SecurityDefinitionRequest),
        (Tag.Symbol, symbol),
        (Tag.SecurityType, "CS"),
        (Tag.SecurityReqID, req_id),
        (Tag.SecurityRequestType, 3),  # List securities
        (9951, 3),
    )

    return request_msg


def historical_market_data_request_message_factory(
    security_id: str,
    from_date: datetime = None,
    to_date: datetime = None,
    connection_name: str = "market_data",
) -> FIXMessage:

    if from_date is None:
        from_date = datetime.combine(date(2015, 1, 1), datetime.min.time())

    if to_date is None:
        to_date = datetime.utcnow()

    request_msg = generic_message_factory(
        (Tag.MsgType, MsgType.MarketDataRequest),
        (Tag.MDReqID, uuid.uuid4().hex),
        (Tag.SubscriptionRequestType, "h"),  # Historical request
        (Tag.MarketDepth, 0),  # Full book
    )

    request_msg.NoRelatedSym = Group(
        (Tag.NoRelatedSym, 1),
        (Tag.SecurityID, security_id),
        template=wtfix_settings.get_group_templates(
            connection_name=connection_name, identifiers=[Tag.NoRelatedSym]
        )[Tag.NoRelatedSym][MsgType.MarketDataRequest],
    )

    request_msg[Tag.NoMDEntryTypes] = Group(
        (Tag.NoMDEntryTypes, 2),
        (Tag.MDEntryType, 2),
        (Tag.MDEntryType, "h"),
        template=wtfix_settings.get_group_templates(
            connection_name=connection_name, identifiers=[Tag.NoMDEntries]
        )[Tag.NoMDEntries]["*"],
    )

    request_msg[9956] = 1  # OHCL interval
    request_msg[9957] = 4  # OHLC type = days
    request_msg[9958] = int(from_date.timestamp())
    request_msg[9959] = int(to_date.timestamp())
    request_msg[9960] = 1  # Historical OHLC

    return request_msg


def market_data_request_message_factory(
    security_id: str, connection_name: str = "market_data"
) -> FIXMessage:

    request_msg = generic_message_factory(
        (Tag.MsgType, MsgType.MarketDataRequest),
        (Tag.MDReqID, uuid.uuid4().hex),
        (Tag.SubscriptionRequestType, 1),  # Snapshot + updates
        (Tag.MarketDepth, 0),  # Full book
        (Tag.MDUpdateType, 1),
        (Tag.AggregatedBook, "Y"),
    )

    request_msg.NoRelatedSym = Group(
        (Tag.NoRelatedSym, 1),
        (Tag.SecurityID, security_id),
        template=wtfix_settings.get_group_templates(
            connection_name=connection_name, identifiers=[Tag.NoRelatedSym]
        )[Tag.NoRelatedSym][MsgType.MarketDataRequest],
    )

    request_msg.NoMDEntryTypes = Group(
        (Tag.NoMDEntryTypes, 12),
        # (Tag.MDEntryType, "l"),  # Previous close
        (Tag.MDEntryType, "0"),  # Bid
        (Tag.MDEntryType, "1"),  # Offer
        (Tag.MDEntryType, "2"),  # Last trade
        (Tag.MDEntryType, "7"),  # Trading session high
        (Tag.MDEntryType, "8"),  # Trading session low
        (Tag.MDEntryType, "B"),  # Total volume traded
        (Tag.MDEntryType, "D"),  # Best bid
        (Tag.MDEntryType, "F"),  # Best offer
        (Tag.MDEntryType, "0"),  # Bid
        (Tag.MDEntryType, "1"),  # Offer
        (Tag.MDEntryType, "X"),  # 52 week high
        (Tag.MDEntryType, "W"),  # 52 week low
        template=wtfix_settings.get_group_templates(
            connection_name=connection_name, identifiers=[Tag.NoMDEntries]
        )[Tag.NoMDEntries]["*"],
    )

    return request_msg
