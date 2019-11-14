import uuid
from datetime import datetime, date

from wtfix.conf import settings
from wtfix.protocol.fix._44.spec import FIX44Protocol

from wtfix.message.collections import Group
from wtfix.message.message import generic_message_factory, FIXMessage


def security_definition_request_message_factory(
    symbol: str = "^.*$", req_id: str = None
) -> FIXMessage:
    if req_id is None:
        req_id = uuid.uuid4().hex

    request_msg = generic_message_factory(
        (FIX44Protocol.Tag.MsgType, FIX44Protocol.MsgType.SecurityDefinitionRequest),
        (FIX44Protocol.Tag.Symbol, symbol),
        (FIX44Protocol.Tag.SecurityType, "CS"),
        (FIX44Protocol.Tag.SecurityReqID, req_id),
        (FIX44Protocol.Tag.SecurityRequestType, 3),  # List securities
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
        (FIX44Protocol.Tag.MsgType, FIX44Protocol.MsgType.MarketDataRequest),
        (FIX44Protocol.Tag.MDReqID, uuid.uuid4().hex),
        (FIX44Protocol.Tag.SubscriptionRequestType, "h"),  # Historical request
        (FIX44Protocol.Tag.MarketDepth, 0),  # Full book
    )

    request_msg.NoRelatedSym = Group(
        (FIX44Protocol.Tag.NoRelatedSym, 1),
        (FIX44Protocol.Tag.SecurityID, security_id),
        template=settings.get_group_templates(
            connection_name=connection_name,
            identifiers=[FIX44Protocol.Tag.NoRelatedSym],
        )[FIX44Protocol.Tag.NoRelatedSym][FIX44Protocol.MsgType.MarketDataRequest],
    )

    request_msg[FIX44Protocol.Tag.NoMDEntryTypes] = Group(
        (FIX44Protocol.Tag.NoMDEntryTypes, 2),
        (FIX44Protocol.Tag.MDEntryType, 2),
        (FIX44Protocol.Tag.MDEntryType, "h"),
        template=settings.get_group_templates(
            connection_name=connection_name, identifiers=[FIX44Protocol.Tag.NoMDEntries]
        )[FIX44Protocol.Tag.NoMDEntries]["*"],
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
        (FIX44Protocol.Tag.MsgType, FIX44Protocol.MsgType.MarketDataRequest),
        (FIX44Protocol.Tag.MDReqID, uuid.uuid4().hex),
        (FIX44Protocol.Tag.SubscriptionRequestType, 1),  # Snapshot + updates
        (FIX44Protocol.Tag.MarketDepth, 0),  # Full book
        (FIX44Protocol.Tag.MDUpdateType, 1),
        (FIX44Protocol.Tag.AggregatedBook, "Y"),
    )

    request_msg.NoRelatedSym = Group(
        (FIX44Protocol.Tag.NoRelatedSym, 1),
        (FIX44Protocol.Tag.SecurityID, security_id),
        template=settings.get_group_templates(
            connection_name=connection_name,
            identifiers=[FIX44Protocol.Tag.NoRelatedSym],
        )[FIX44Protocol.Tag.NoRelatedSym][FIX44Protocol.MsgType.MarketDataRequest],
    )

    request_msg.NoMDEntryTypes = Group(
        (FIX44Protocol.Tag.NoMDEntryTypes, 12),
        # (Tag.MDEntryType, "l"),  # Previous close
        (FIX44Protocol.Tag.MDEntryType, "0"),  # Bid
        (FIX44Protocol.Tag.MDEntryType, "1"),  # Offer
        (FIX44Protocol.Tag.MDEntryType, "2"),  # Last trade
        (FIX44Protocol.Tag.MDEntryType, "7"),  # Trading session high
        (FIX44Protocol.Tag.MDEntryType, "8"),  # Trading session low
        (FIX44Protocol.Tag.MDEntryType, "B"),  # Total volume traded
        (FIX44Protocol.Tag.MDEntryType, "D"),  # Best bid
        (FIX44Protocol.Tag.MDEntryType, "F"),  # Best offer
        (FIX44Protocol.Tag.MDEntryType, "0"),  # Bid
        (FIX44Protocol.Tag.MDEntryType, "1"),  # Offer
        (FIX44Protocol.Tag.MDEntryType, "X"),  # 52 week high
        (FIX44Protocol.Tag.MDEntryType, "W"),  # 52 week low
        template=settings.get_group_templates(
            connection_name=connection_name, identifiers=[FIX44Protocol.Tag.NoMDEntries]
        )[FIX44Protocol.Tag.NoMDEntries]["*"],
    )

    return request_msg
