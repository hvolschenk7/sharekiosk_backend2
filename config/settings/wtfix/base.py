"""
Base settings to build other settings files upon.
"""
import copy
import logging
import os
from distutils.util import strtobool
from pathlib import Path

from dotenv import load_dotenv
from wtfix.core.klass import get_class_from_module_string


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
REDIS_URI = os.getenv("REDIS_URI")

# CONNECTIONS
# ------------------------------------------------------------------------------

# Get protocol Type so that we can configure repeating groups on a per-protocol basis
protocol_class = "wtfix.protocol.fix._44.spec.FIXProtocol"
protocol = get_class_from_module_string(protocol_class)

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
    "PROTOCOL": protocol_class,
    # MESSAGE STORE
    "MESSAGE_STORE": {
        "CLASS": "wtfix.apps.store.RedisStore",
        "ENCODER": "wtfix.core.encoders.JSONMessageEncoder",
        "DECODER": "wtfix.core.decoders.JSONMessageDecoder",
    },
    # REPEATING GROUPS
    "GROUP_TEMPLATES": {
        # Security Definition (d)
        protocol.Tag.NoSecurityAltID: {
            "*": [protocol.Tag.SecurityAltID, protocol.Tag.SecurityAltIDSource]
        },  # Security display name
        protocol.Tag.DerivativeSymbolSfx: {
            "*": [
                protocol.Tag.DerivativeSecurityIDSource,
                protocol.Tag.DerivativeSecurityID,
            ]
        },  # Derivative ID
        protocol.Tag.NoEvents: {
            "*": [
                protocol.Tag.EventType,
                protocol.Tag.EventDate,
                protocol.Tag.EventTime,
                protocol.Tag.UnitOfMeasureQty,
            ]
        },  # Events
        protocol.Tag.NoRelatedSym: {
            # Historical Market Data Request (V)
            protocol.MsgType.MarketDataRequest: [protocol.Tag.SecurityID],
            # News (B)
            protocol.MsgType.News: [protocol.Tag.Symbol],
        },
        protocol.Tag.NoMDEntryTypes: {"*": [protocol.Tag.MDEntryType]},
        # Market Data Request (V), Market Data Snapshot (W), Market Data Incremental Refresh (X)
        protocol.Tag.NoMDEntries: {
            "*": [
                protocol.Tag.MDEntryType,
                protocol.Tag.MDEntryPx,
                protocol.Tag.MDEntrySize,
                protocol.Tag.MDEntryDate,
                protocol.Tag.MDEntryTime,
                protocol.Tag.MDUpdateAction,
                protocol.Tag.OpenCloseSettlFlag,
                protocol.Tag.NumberOfOrders,
                protocol.Tag.MDEntryPositionNo,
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
    protocol.Tag.NoMiscFees: {
        "*": [protocol.Tag.MiscFeeAmt, protocol.Tag.MiscFeeType]
    }  # Fees
}

CONNECTIONS = {
    "market_data": MARKET_DATA_SETTINGS,
    "order_management": ORDER_MANAGEMENT_SETTINGS,
}
