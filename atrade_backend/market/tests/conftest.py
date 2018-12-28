import pytest
from wtfix.message.fieldset import Group
from wtfix.message.message import generic_message_factory
from wtfix.protocol.common import Tag


@pytest.fixture
def security_definition_message():
    """
    Sample Security Definition message (MsgType "d")
    :return:
    """
    security_definition_message = generic_message_factory(
        (Tag.Currency, "ZAR"),
        (Tag.SecurityID, "1000000053"),
        (Tag.Quantity, 100000),
        (Tag.Symbol, "TEST"),
        (Tag.SettlType, 3),
        (Tag.ExDestination, "4 AXT Showcase"),
        (Tag.Issuer, "ISSUER1"),
        (Tag.SecurityDesc, "TEST"),
        (Tag.SecurityType, "CS"),
        (Tag.SecurityExchange, "4 AXT Showcase"),
        (Tag.IssueDate, "20160702"),
        (Tag.MarketDepth, 5),
        (Tag.SecurityTradingStatus, 24),
        (Tag.MinTradeVol, 1),
        (Tag.SettlPrice, 296),
        (9952, "South African Equities"),
        (10196, "72333.0000000"),
        (10197, 296),
        (16458, 0),
        (10200, "Y")
    )

    security_definition_message.set_group(
        Group(
            (Tag.NoSecurityAltID, 1),
            [Tag.SecurityAltID, Tag.SecurityAltIDSource],
            (Tag.SecurityAltID, "TEST Desc"),
            (Tag.SecurityAltIDSource, "001"),
        )
    )

    security_definition_message.set_group(
        Group(
            (Tag.NoEvents, 1),
            [Tag.EventType, Tag.EventDate, Tag.EventTime, Tag.UnitOfMeasureQty],
            (Tag.EventType, 5),
            (Tag.EventDate, "20160712"),
            (Tag.EventTime, "16:00:00"),
            (Tag.UnitOfMeasureQty, 1),
        )
    )

    return security_definition_message


@pytest.fixture
def market_data_snapshot_message():
    """
    Sample Market Data Snapshot message (MsgType "W")
    :return:
    """
    market_data_snapshot_message = generic_message_factory(
        (Tag.SecurityID, "1000000053"),
        (Tag.MDReqID, 0),
        (Tag.SubscriptionRequestType, "h"),
        (Tag.NoMDEntryTypes, 1),
        (Tag.MDEntryType, "h"),
    )

    market_data_snapshot_message.set_group(
        Group(
            (Tag.NoMDEntries, 2),
            [
                Tag.MDEntryType,
                Tag.MDEntryPx,
                Tag.MDEntryDate,
                Tag.MDEntryTime,
                Tag.OpenCloseSettlFlag
            ],
            (Tag.MDEntryType, "4"),  # Opening Price
            (Tag.MDEntryPx, "0"),
            (Tag.MDEntryDate, "20181030"),
            (Tag.MDEntryTime, "12:00: 00"),
            (Tag.MDEntryType, "5"),  # Closing Price
            (Tag.MDEntryPx, "10"),
            (Tag.MDEntryDate, "20181030"),
            (Tag.MDEntryTime, "12:00: 00"),
        )
    )

    return market_data_snapshot_message
