"""
Base settings to build other settings files upon.
"""
import copy
import logging
import os
from distutils.util import strtobool
from pathlib import Path

from dotenv import load_dotenv
from wtfix.protocol.common import Tag, MsgType

load_dotenv()

ROOT_DIR = Path(__file__).parents[
    3
]  # (atrade_backend/config/settings/wtfix/base.py - 3 = atrade_backend/)


# GENERAL
# ------------------------------------------------------------------------------
DEBUG = bool(strtobool(os.getenv("DEBUG", "False")))
LOGGING_LEVEL = logging.INFO

# Local time zone. Choices are
# http://en.wikipedia.org/wiki/List_of_tz_zones_by_name
# though not all of them may be available with every OS.
# In Windows, this must be set to your system time zone.
TIME_ZONE = "Africa/Johannesburg"
USE_TZ = True

# REDIS
# ------------------------------------------------------------------------------
REDIS_URI = os.getenv("REDIS_URI")

# MESSAGE STORE
# ------------------------------------------------------------------------------
MESSAGE_STORE = os.getenv("MESSAGE_STORE", "wtfix.apps.store.RedisStore")

# CONNECTIONS
# ------------------------------------------------------------------------------

MARKET_DATA_SETTINGS = {
    "HEARTBEAT_INT": 30,
    "HOST": os.getenv("HOST"),
    "PORT": os.getenv("MARKET_DATA_PORT"),
    "SENDER": os.getenv("SENDER"),
    "TARGET": os.getenv("MARKET_DATA_TARGET"),
    "USERNAME": os.getenv("USERNAME"),
    "PASSWORD": os.getenv("PASSWORD"),
    # APPS
    "PIPELINE_APPS": [
        "atrade_backend.market.wtfix.apps.utils.SentinelApp",
        "atrade_backend.market.wtfix.apps.data.MarketDataServerApp",
        "wtfix.apps.admin.HeartbeatApp",
        "wtfix.apps.admin.AuthenticationApp",
        "wtfix.apps.admin.SeqNumManagerApp",
        "wtfix.apps.store.MessageStoreApp",
        "wtfix.apps.utils.InboundLoggingApp",
        "wtfix.apps.parsers.RawMessageParserApp",
        "wtfix.apps.utils.OutboundLoggingApp",
        "wtfix.apps.wire.WireCommsApp",
        "wtfix.apps.sessions.ClientSessionApp",
    ],
    # REPEATING GROUPS
    "GROUP_TEMPLATES": {
        # Security Definition (d)
        Tag.NoSecurityAltID: {
            MsgType.SecurityDefinition: [Tag.SecurityAltID, Tag.SecurityAltIDSource]
        },  # Security display name
        Tag.DerivativeSymbolSfx: {
            MsgType.SecurityDefinition: [
                Tag.DerivativeSecurityIDSource,
                Tag.DerivativeSecurityID,
            ]
        },  # Derivative ID
        Tag.NoEvents: {
            MsgType.SecurityDefinition: [
                Tag.EventType,
                Tag.EventDate,
                Tag.EventTime,
                Tag.UnitOfMeasureQty,
            ]
        },  # Events
        Tag.NoRelatedSym: {
            # Historical Market Data Request (V)
            MsgType.MarketDataRequest: [Tag.SecurityID],
            # News (B)
            MsgType.News: [Tag.Symbol],
        },
        Tag.NoMDEntryTypes: {MsgType.MarketDataRequest: [Tag.MDEntryType]},
        # Market Data Request (V), Market Data Snapshot (W), Market Data Incremental Refresh (X)
        Tag.NoMDEntries: {
            f"{MsgType.MarketDataRequest}"
            f"{MsgType.MarketDataSnapshotFullRefresh}"
            f"{MsgType.MarketDataIncrementalRefresh}": [
                Tag.MDEntryType,
                Tag.MDEntryPx,
                Tag.MDEntrySize,
                Tag.MDEntryDate,
                Tag.MDEntryTime,
                Tag.MDUpdateAction,
                Tag.OpenCloseSettlFlag,
                Tag.NumberOfOrders,
                Tag.MDEntryPositionNo,
            ]
        },  # Market data
    },
}

ORDER_MANAGEMENT_SETTINGS = copy.deepcopy(MARKET_DATA_SETTINGS)
ORDER_MANAGEMENT_SETTINGS["PORT"] = os.getenv("ORDER_MANAGEMENT_PORT")
ORDER_MANAGEMENT_SETTINGS["TARGET"] = os.getenv("ORDER_MANAGEMENT_TARGET")
ORDER_MANAGEMENT_SETTINGS["PIPELINE_APPS"] = [
    "atrade_backend.market.wtfix.apps.utils.SentinelApp",
    "atrade_backend.market.wtfix.apps.orders.OrderManagementServerApp",
    "wtfix.apps.brokers.RedisPubSubApp",
    "wtfix.apps.admin.HeartbeatApp",
    "wtfix.apps.admin.AuthenticationApp",
    "wtfix.apps.admin.SeqNumManagerApp",
    "wtfix.apps.store.MessageStoreApp",
    "wtfix.apps.utils.InboundLoggingApp",
    "wtfix.apps.parsers.RawMessageParserApp",
    "wtfix.apps.utils.OutboundLoggingApp",
    "wtfix.apps.wire.WireCommsApp",
    "wtfix.apps.sessions.ClientSessionApp",
]
ORDER_MANAGEMENT_SETTINGS["GROUP_TEMPLATES"] = {
    # Execution Report (8)
    Tag.NoMiscFees: {MsgType.ExecutionReport: [Tag.MiscFeeAmt, Tag.MiscFeeType]}  # Fees
}

CONNECTIONS = {
    "market_data": MARKET_DATA_SETTINGS,
    "order_management": ORDER_MANAGEMENT_SETTINGS,
}
