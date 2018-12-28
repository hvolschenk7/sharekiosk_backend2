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
        (Tag.SecurityID, "1000000001"),
        (Tag.Quantity, 100_000_000),
        (Tag.Symbol, "TEST"),
        (Tag.SettlType, 3),
        (Tag.ExDestination, "4 AXT Showcase"),
        (Tag.Issuer, "ISSUER1"),
        (Tag.SecurityDesc, "TEST"),
        (Tag.SecurityType, "CS"),
        (Tag.SecurityExchange, "4 AXT Showcase"),
        # (Tag.IssueDate, "20160702"),
        (Tag.MarketDepth, 5),
        (Tag.SecurityTradingStatus, 24),
        (Tag.MinTradeVol, 1),
        (Tag.SettlPrice, 1_000),
        (9901, 1),
        (9902, 100),
        (9903, 0.010000),
        (9905, 0),
        (9911, 100),
        (9912, 1000),
        (9913, 100),
        (9914, 0),
        (9917, 1),
        (9952, "South African Equities"),
        (9953, 0),
        (9954, "4AX_SCHEDULE"),
        (9955, "4AX_Security_schedule"),
        (10192, 7.6500000000000004),
        (10196, "72333.0000000"),
        (10197, 1_200),
        (10198, ""),
        (10199, "ZA209359"),
        (10212, 1_200),
        (10213, 0),
        (10214, 0),
        (10561, 1),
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
        )
    )

    security_definition_message.set_group(
        Group(
            (Tag.DerivativeSymbolSfx, 1),
            [Tag.DerivativeSecurityIDSource, Tag.DerivativeSecurityID],
            (Tag.DerivativeSecurityIDSource, 4),
            (Tag.DerivativeSecurityID, "ZAE400000"),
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
        (Tag.SecurityID, "1000000001"),
        (Tag.MDReqID, 0),
        (Tag.SubscriptionRequestType, "h"),
        (Tag.NoMDEntryTypes, 1),
        (Tag.MDEntryType, 2),
        (9960, 1),
        (9961, 1),
        (10046, 100),
    )

    market_data_snapshot_message.set_group(
        Group(
            (Tag.NoMDEntries, 14),
            [
                Tag.MDEntryType,
                Tag.MDEntryPx,
                Tag.MDEntryDate,
                Tag.MDEntryTime,
                Tag.OpenCloseSettlFlag
            ],
            # Dec 1st, 2018 data:
            (Tag.MDEntryType, "4"),  # Opening price
            (Tag.MDEntryPx, "5"),
            (Tag.MDEntryType, "5"),  # Closing price
            (Tag.MDEntryPx, "10"),
            (Tag.MDEntryType, "7"),  # Trading session high price
            (Tag.MDEntryPx, "15"),
            (Tag.MDEntryType, "8"),  # Trading session low price
            (Tag.MDEntryPx, "12"),
            (Tag.MDEntryType, "B"),  # Total traded volume
            (Tag.MDEntryPx, "100"),
            (Tag.MDEntryType, "v"),  # Trade value
            (Tag.MDEntryPx, "1000"),
            (Tag.MDEntryType, "s"),  # Date?
            (Tag.MDEntryDate, "20181201"),
            (Tag.MDEntryTime, "00:00:00"),
            # Dec 2nd, 2018 data:
            (Tag.MDEntryType, "4"),  # Opening price
            (Tag.MDEntryPx, "6"),
            (Tag.MDEntryType, "5"),  # Closing price
            (Tag.MDEntryPx, "11"),
            (Tag.MDEntryType, "7"),  # Trading session high price
            (Tag.MDEntryPx, "16"),
            (Tag.MDEntryType, "8"),  # Trading session low price
            (Tag.MDEntryPx, "13"),
            (Tag.MDEntryType, "B"),  # Total traded volume
            (Tag.MDEntryPx, "101"),
            (Tag.MDEntryType, "v"),  # Trade value
            (Tag.MDEntryPx, "1001"),
            (Tag.MDEntryType, "s"),  # Date?
            (Tag.MDEntryDate, "20181202"),
            (Tag.MDEntryTime, "00:00:00"),
        )
    )

    return market_data_snapshot_message
