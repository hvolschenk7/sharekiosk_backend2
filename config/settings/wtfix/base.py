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
from sharekiosk_backend.market.wtfix.protocol.argo.spec import ArgoFIXProtocol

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
    "PROTOCOL": "sharekiosk_backend.market.wtfix.protocol.argo.spec.ArgoFIXProtocol",
    # MESSAGE STORE
    "MESSAGE_STORE": {
        "CLASS": "wtfix.apps.store.RedisStore",
        "ENCODER": "wtfix.core.encoders.JSONMessageEncoder",
        "DECODER": "wtfix.core.decoders.JSONMessageDecoder",
    },
    # REPEATING GROUPS
    "GROUP_TEMPLATES": {
        # Security Definition (d)
        ArgoFIXProtocol.Tag.NoSecurityAltID: {
            "*": [
                ArgoFIXProtocol.Tag.SecurityAltID,
                ArgoFIXProtocol.Tag.SecurityAltIDSource,
            ]
        },  # Security display name
        ArgoFIXProtocol.Tag.DerivativeSecurityIDGroup: {
            "*": [
                ArgoFIXProtocol.Tag.DerivativeSecurityIDSource,
                ArgoFIXProtocol.Tag.DerivativeSecurityID,
            ]
        },  # Derivative ID
        ArgoFIXProtocol.Tag.NoEvents: {
            "*": [
                ArgoFIXProtocol.Tag.EventType,
                ArgoFIXProtocol.Tag.EventDate,
                ArgoFIXProtocol.Tag.EventTime,
                ArgoFIXProtocol.Tag.UnitOfMeasureQty,
            ]
        },  # Events
        ArgoFIXProtocol.Tag.NoRelatedSym: {
            # Historical Market Data Request (V)
            ArgoFIXProtocol.MsgType.MarketDataRequest: [ArgoFIXProtocol.Tag.SecurityID],
            # News (B)
            ArgoFIXProtocol.MsgType.News: [ArgoFIXProtocol.Tag.Symbol],
        },
        ArgoFIXProtocol.Tag.NoMDEntryTypes: {"*": [ArgoFIXProtocol.Tag.MDEntryType]},
        # Market Data Request (V), Market Data Snapshot (W), Market Data Incremental Refresh (X)
        ArgoFIXProtocol.Tag.NoMDEntries: {
            "*": [
                ArgoFIXProtocol.Tag.MDEntryType,
                ArgoFIXProtocol.Tag.MDEntryPx,
                ArgoFIXProtocol.Tag.MDEntrySize,
                ArgoFIXProtocol.Tag.MDEntryDate,
                ArgoFIXProtocol.Tag.MDEntryTime,
                ArgoFIXProtocol.Tag.MDUpdateAction,
                ArgoFIXProtocol.Tag.OpenCloseSettlFlag,
                ArgoFIXProtocol.Tag.NumberOfOrders,
                ArgoFIXProtocol.Tag.MDEntryPositionNo,
            ]
        },  # Market data
    },
}

ORDER_MANAGEMENT_SETTINGS = copy.deepcopy(MARKET_DATA_SETTINGS)
ORDER_MANAGEMENT_SETTINGS["PORT"] = os.getenv("ORDER_MANAGEMENT_PORT")
ORDER_MANAGEMENT_SETTINGS["TARGET"] = os.getenv("ORDER_MANAGEMENT_TARGET")
ORDER_MANAGEMENT_SETTINGS["PIPELINE_APPS"] = [
    "sharekiosk_backend.market.wtfix.apps.utils.SentinelApp",
    # "sharekiosk_backend.market.wtfix.apps.audit.FixMessageAuditApp",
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
    ArgoFIXProtocol.Tag.NoMiscFees: {
        "*": [ArgoFIXProtocol.Tag.MiscFeeAmt, ArgoFIXProtocol.Tag.MiscFeeType]
    }  # Fees
}

# Import order- and trading history from the exchange going back this many days. This adds a date filter to the
# mass status request (type 'AF') and trade capture report request (type 'AD') messages to reduce the number of
# FIX messages that need to be processed when we connect. Leave blank to retrieve the entire history.
ORDER_HISTORY_TIMEFRAME = int(os.getenv("ORDER_HISTORY_TIMEFRAME", 14))

CONNECTIONS = {
    "default": MARKET_DATA_SETTINGS,
    "market_data": MARKET_DATA_SETTINGS,
    "order_management": ORDER_MANAGEMENT_SETTINGS,
}
