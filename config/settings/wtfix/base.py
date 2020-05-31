"""
Base settings to build other settings files upon.
"""
import copy
import logging
import os
from distutils.util import strtobool
from pathlib import Path

import redis
from dotenv import load_dotenv
from wtfix.protocol.fix._44.spec import FIX44Protocol

load_dotenv()

ROOT_DIR = Path(__file__).parents[
    3
]  # (sharekiosk_backend/config/settings/wtfix/base.py - 3 = sharekiosk_backend/)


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
# WTFIX message store (LRU cache) and Redis Pub/Sub for sending and receiving messages
REDIS_WTFIX_URI = os.getenv("REDIS_WTFIX_URI")
REDIS_WTFIX = redis.Redis.from_url(REDIS_WTFIX_URI)


# CONNECTIONS
# ------------------------------------------------------------------------------

# Get protocol Type so that we can configure repeating groups on a per-protocol basis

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
        "wtfix.apps.utils.PipelineTerminationApp",
        "sharekiosk_backend.market.wtfix.apps.utils.SentinelApp",
        "sharekiosk_backend.market.wtfix.apps.data.MarketDataServerApp",
        "sharekiosk_backend.market.wtfix.apps.data.MarketDataRedisPubSubApp",
        "wtfix.apps.admin.HeartbeatApp",
        "sharekiosk_backend.market.wtfix.apps.admin.ArgoAuthenticationApp",
        "wtfix.apps.admin.SeqNumManagerApp",
        "wtfix.apps.store.MessageStoreApp",
        "wtfix.apps.utils.InboundLoggingApp",
        "wtfix.apps.parsers.RawMessageParserApp",
        "wtfix.apps.utils.OutboundLoggingApp",
        "wtfix.apps.wire.WireCommsApp",
        "wtfix.apps.sessions.ClientSessionApp",
    ],
    # PROTOCOL
    "PROTOCOL": "wtfix.protocol.fix._44.spec.FIXProtocol",
    # MESSAGE STORE
    "MESSAGE_STORE": {
        "CLASS": "wtfix.apps.store.RedisStore",
        "ENCODER": "wtfix.core.encoders.JSONMessageEncoder",
        "DECODER": "wtfix.core.decoders.JSONMessageDecoder",
    },
    # REPEATING GROUPS
    "GROUP_TEMPLATES": {
        # Security Definition (d)
        FIX44Protocol.Tag.NoSecurityAltID: {
            "*": [
                FIX44Protocol.Tag.SecurityAltID,
                FIX44Protocol.Tag.SecurityAltIDSource,
            ]
        },  # Security display name
        FIX44Protocol.Tag.DerivativeSymbolSfx: {
            "*": [
                FIX44Protocol.Tag.DerivativeSecurityIDSource,
                FIX44Protocol.Tag.DerivativeSecurityID,
            ]
        },  # Derivative ID
        FIX44Protocol.Tag.NoEvents: {
            "*": [
                FIX44Protocol.Tag.EventType,
                FIX44Protocol.Tag.EventDate,
                FIX44Protocol.Tag.EventTime,
                FIX44Protocol.Tag.UnitOfMeasureQty,
            ]
        },  # Events
        FIX44Protocol.Tag.NoRelatedSym: {
            # Historical Market Data Request (V)
            FIX44Protocol.MsgType.MarketDataRequest: [FIX44Protocol.Tag.SecurityID],
            # News (B)
            FIX44Protocol.MsgType.News: [FIX44Protocol.Tag.Symbol],
        },
        FIX44Protocol.Tag.NoMDEntryTypes: {"*": [FIX44Protocol.Tag.MDEntryType]},
        # Market Data Request (V), Market Data Snapshot (W), Market Data Incremental Refresh (X)
        FIX44Protocol.Tag.NoMDEntries: {
            "*": [
                FIX44Protocol.Tag.MDEntryType,
                FIX44Protocol.Tag.MDEntryPx,
                FIX44Protocol.Tag.MDEntrySize,
                FIX44Protocol.Tag.MDEntryDate,
                FIX44Protocol.Tag.MDEntryTime,
                FIX44Protocol.Tag.MDUpdateAction,
                FIX44Protocol.Tag.OpenCloseSettlFlag,
                FIX44Protocol.Tag.NumberOfOrders,
                FIX44Protocol.Tag.MDEntryPositionNo,
            ]
        },  # Market data
    },
}

ORDER_MANAGEMENT_SETTINGS = copy.deepcopy(MARKET_DATA_SETTINGS)
ORDER_MANAGEMENT_SETTINGS["PORT"] = os.getenv("ORDER_MANAGEMENT_PORT")
ORDER_MANAGEMENT_SETTINGS["TARGET"] = os.getenv("ORDER_MANAGEMENT_TARGET")
ORDER_MANAGEMENT_SETTINGS["PIPELINE_APPS"] = [
    "sharekiosk_backend.market.wtfix.apps.utils.SentinelApp",
    "sharekiosk_backend.market.wtfix.apps.orders.OrderManagementServerApp",
    "sharekiosk_backend.market.wtfix.apps.orders.OrderManagementRedisPubSubApp",
    "wtfix.apps.admin.HeartbeatApp",
    "sharekiosk_backend.market.wtfix.apps.admin.ArgoAuthenticationApp",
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
    FIX44Protocol.Tag.NoMiscFees: {
        "*": [FIX44Protocol.Tag.MiscFeeAmt, FIX44Protocol.Tag.MiscFeeType]
    }  # Fees
}

CONNECTIONS = {
    "default": MARKET_DATA_SETTINGS,
    "market_data": MARKET_DATA_SETTINGS,
    "order_management": ORDER_MANAGEMENT_SETTINGS,
}
