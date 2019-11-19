import uuid
from datetime import datetime, date

from wtfix.conf import settings
from wtfix.protocol.contextlib import connection, connection_manager

from wtfix.message.collections import Group
from wtfix.message.message import generic_message_factory, FIXMessage


def security_definition_request_message_factory(
    symbol: str = "^.*$", req_id: str = None
) -> FIXMessage:

    with connection_manager("market_data"):
        if req_id is None:
            req_id = uuid.uuid4().hex

        request_msg = generic_message_factory(
            (
                connection.protocol.Tag.MsgType,
                connection.protocol.MsgType.SecurityDefinitionRequest,
            ),
            (connection.protocol.Tag.Symbol, symbol),
            (connection.protocol.Tag.SecurityType, "CS"),
            (connection.protocol.Tag.SecurityReqID, req_id),
            (connection.protocol.Tag.SecurityRequestType, 3),  # List securities
            (9951, 3),
        )

        return request_msg


def historical_market_data_request_message_factory(
    security_id: str, from_date: datetime = None, to_date: datetime = None
) -> FIXMessage:

    with connection_manager("market_data") as conn:
        if from_date is None:
            from_date = datetime.combine(date(2015, 1, 1), datetime.min.time())

        if to_date is None:
            to_date = datetime.utcnow()

        request_msg = generic_message_factory(
            (
                connection.protocol.Tag.MsgType,
                connection.protocol.MsgType.MarketDataRequest,
            ),
            (connection.protocol.Tag.MDReqID, uuid.uuid4().hex),
            (
                connection.protocol.Tag.SubscriptionRequestType,
                "h",
            ),  # Historical request
            (connection.protocol.Tag.MarketDepth, 0),  # Full book
        )

        request_msg.NoRelatedSym = Group(
            (connection.protocol.Tag.NoRelatedSym, 1),
            (connection.protocol.Tag.SecurityID, security_id),
            template=settings.get_group_templates(
                connection_name=conn.name,
                identifiers=[connection.protocol.Tag.NoRelatedSym],
            )[connection.protocol.Tag.NoRelatedSym][
                connection.protocol.MsgType.MarketDataRequest
            ],
        )

        request_msg[connection.protocol.Tag.NoMDEntryTypes] = Group(
            (connection.protocol.Tag.NoMDEntryTypes, 2),
            (connection.protocol.Tag.MDEntryType, 2),
            (connection.protocol.Tag.MDEntryType, "h"),
            template=settings.get_group_templates(
                connection_name=conn.name,
                identifiers=[connection.protocol.Tag.NoMDEntries],
            )[connection.protocol.Tag.NoMDEntries]["*"],
        )

        request_msg[9956] = 1  # OHCL interval
        request_msg[9957] = 4  # OHLC type = days
        request_msg[9958] = int(from_date.timestamp())
        request_msg[9959] = int(to_date.timestamp())
        request_msg[9960] = 1  # Historical OHLC

        return request_msg


def market_data_request_message_factory(security_id: str) -> FIXMessage:

    with connection_manager("market_data") as conn:
        request_msg = generic_message_factory(
            (
                connection.protocol.Tag.MsgType,
                connection.protocol.MsgType.MarketDataRequest,
            ),
            (connection.protocol.Tag.MDReqID, uuid.uuid4().hex),
            (connection.protocol.Tag.SubscriptionRequestType, 1),  # Snapshot + updates
            (connection.protocol.Tag.MarketDepth, 0),  # Full book
            (connection.protocol.Tag.MDUpdateType, 1),
            (connection.protocol.Tag.AggregatedBook, "Y"),
        )

        request_msg.NoRelatedSym = Group(
            (connection.protocol.Tag.NoRelatedSym, 1),
            (connection.protocol.Tag.SecurityID, security_id),
            template=settings.get_group_templates(
                conn.name, identifiers=[connection.protocol.Tag.NoRelatedSym]
            )[connection.protocol.Tag.NoRelatedSym][
                connection.protocol.MsgType.MarketDataRequest
            ],
        )

        request_msg.NoMDEntryTypes = Group(
            (connection.protocol.Tag.NoMDEntryTypes, 12),
            # (Tag.MDEntryType, "l"),  # Previous close
            (connection.protocol.Tag.MDEntryType, "0"),  # Bid
            (connection.protocol.Tag.MDEntryType, "1"),  # Offer
            (connection.protocol.Tag.MDEntryType, "2"),  # Last trade
            (connection.protocol.Tag.MDEntryType, "7"),  # Trading session high
            (connection.protocol.Tag.MDEntryType, "8"),  # Trading session low
            (connection.protocol.Tag.MDEntryType, "B"),  # Total volume traded
            (connection.protocol.Tag.MDEntryType, "D"),  # Best bid
            (connection.protocol.Tag.MDEntryType, "F"),  # Best offer
            (connection.protocol.Tag.MDEntryType, "0"),  # Bid
            (connection.protocol.Tag.MDEntryType, "1"),  # Offer
            (connection.protocol.Tag.MDEntryType, "X"),  # 52 week high
            (connection.protocol.Tag.MDEntryType, "W"),  # 52 week low
            template=settings.get_group_templates(
                connection_name=conn.name,
                identifiers=[connection.protocol.Tag.NoMDEntries],
            )[connection.protocol.Tag.NoMDEntries]["*"],
        )

        return request_msg
