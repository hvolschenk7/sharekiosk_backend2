import uuid
from datetime import datetime, date

from wtfix.conf import settings
from wtfix.message.collections import Group
from wtfix.message.message import generic_message_factory, FIXMessage


def security_definition_request_message_factory(
    symbol: str = "^.*$", req_id: str = None
) -> FIXMessage:
    if req_id is None:
        req_id = uuid.uuid4().hex

    request_msg = generic_message_factory(
        (
            settings.protocol.Tag.MsgType,
            settings.protocol.MsgType.SecurityDefinitionRequest,
        ),
        (settings.protocol.Tag.Symbol, symbol),
        (settings.protocol.Tag.SecurityType, "CS"),
        (settings.protocol.Tag.SecurityReqID, req_id),
        (settings.protocol.Tag.SecurityRequestType, 3),  # List securities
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
        (settings.protocol.Tag.MsgType, settings.protocol.MsgType.MarketDataRequest),
        (settings.protocol.Tag.MDReqID, uuid.uuid4().hex),
        (settings.protocol.Tag.SubscriptionRequestType, "h"),  # Historical request
        (settings.protocol.Tag.MarketDepth, 0),  # Full book
    )

    request_msg.NoRelatedSym = Group(
        (settings.protocol.Tag.NoRelatedSym, 1),
        (settings.protocol.Tag.SecurityID, security_id),
        template=settings.get_group_templates(
            connection_name=connection_name,
            identifiers=[settings.protocol.Tag.NoRelatedSym],
        )[settings.protocol.Tag.NoRelatedSym][
            settings.protocol.MsgType.MarketDataRequest
        ],
    )

    request_msg[settings.protocol.Tag.NoMDEntryTypes] = Group(
        (settings.protocol.Tag.NoMDEntryTypes, 2),
        (settings.protocol.Tag.MDEntryType, 2),
        (settings.protocol.Tag.MDEntryType, "h"),
        template=settings.get_group_templates(
            connection_name=connection_name,
            identifiers=[settings.protocol.Tag.NoMDEntries],
        )[settings.protocol.Tag.NoMDEntries]["*"],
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
        (settings.protocol.Tag.MsgType, settings.protocol.MsgType.MarketDataRequest),
        (settings.protocol.Tag.MDReqID, uuid.uuid4().hex),
        (settings.protocol.Tag.SubscriptionRequestType, 1),  # Snapshot + updates
        (settings.protocol.Tag.MarketDepth, 0),  # Full book
        (settings.protocol.Tag.MDUpdateType, 1),
        (settings.protocol.Tag.AggregatedBook, "Y"),
    )

    request_msg.NoRelatedSym = Group(
        (settings.protocol.Tag.NoRelatedSym, 1),
        (settings.protocol.Tag.SecurityID, security_id),
        template=settings.get_group_templates(
            connection_name=connection_name,
            identifiers=[settings.protocol.Tag.NoRelatedSym],
        )[settings.protocol.Tag.NoRelatedSym][
            settings.protocol.MsgType.MarketDataRequest
        ],
    )

    request_msg.NoMDEntryTypes = Group(
        (settings.protocol.Tag.NoMDEntryTypes, 12),
        # (Tag.MDEntryType, "l"),  # Previous close
        (settings.protocol.Tag.MDEntryType, "0"),  # Bid
        (settings.protocol.Tag.MDEntryType, "1"),  # Offer
        (settings.protocol.Tag.MDEntryType, "2"),  # Last trade
        (settings.protocol.Tag.MDEntryType, "7"),  # Trading session high
        (settings.protocol.Tag.MDEntryType, "8"),  # Trading session low
        (settings.protocol.Tag.MDEntryType, "B"),  # Total volume traded
        (settings.protocol.Tag.MDEntryType, "D"),  # Best bid
        (settings.protocol.Tag.MDEntryType, "F"),  # Best offer
        (settings.protocol.Tag.MDEntryType, "0"),  # Bid
        (settings.protocol.Tag.MDEntryType, "1"),  # Offer
        (settings.protocol.Tag.MDEntryType, "X"),  # 52 week high
        (settings.protocol.Tag.MDEntryType, "W"),  # 52 week low
        template=settings.get_group_templates(
            connection_name=connection_name,
            identifiers=[settings.protocol.Tag.NoMDEntries],
        )[settings.protocol.Tag.NoMDEntries]["*"],
    )

    return request_msg
