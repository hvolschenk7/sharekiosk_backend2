"""
Base settings to build other settings files upon.
"""
import logging
import os
from distutils.util import strtobool

from dotenv import load_dotenv
from wtfix.protocol.common import Tag

load_dotenv()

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

# SESSIONS
# ------------------------------------------------------------------------------
SESSIONS = {
    "market_data": {
        "HEARTBEAT_INTERVAL": 30,
        "HOST": os.getenv("HOST"),
        "PORT": os.getenv("PORT"),
        "SENDER_COMP_ID": os.getenv("SENDER_COMP_ID"),
        "TARGET_COMP_ID": os.getenv("TARGET_COMP_ID"),
        "USERNAME": os.getenv("USERNAME", os.getenv("SENDER_COMP_ID")),
        "PASSWORD": os.getenv("PASSWORD"),
        # APPS
        "PIPELINE_APPS": [
            "atrade_backend.market.wtfix.apps.mds.MarketDataServerApp",
            "wtfix.apps.admin.HeartbeatApp",
            "wtfix.apps.admin.AuthenticationApp",
            "wtfix.apps.admin.SeqNumManagerApp",
            "wtfix.apps.parsers.RawMessageParserApp",
            "wtfix.apps.wire.WireCommsApp",
            "wtfix.apps.sessions.ClientSessionApp",
        ],
        # REPEATING GROUPS
        "GROUP_TEMPLATES": {
            # Security Definition (d)
            Tag.NoSecurityAltID: [
                Tag.SecurityAltID,
                Tag.SecurityAltIDSource,
            ],  # Security display name
            Tag.DerivativeSymbolSfx: [
                Tag.DerivativeSecurityIDSource,
                Tag.DerivativeSecurityID,
            ],  # Derivative ID
            Tag.NoEvents: [
                Tag.EventType,
                Tag.EventDate,
                Tag.EventTime,
                Tag.UnitOfMeasureQty,
            ],  # Events
            # Historical Market Data Request (V)
            Tag.NoRelatedSym: [Tag.SecurityID],
            Tag.NoMDEntryTypes: [Tag.MDEntryType],
            # Market Data Snapshot (W), Market Data Incremental Refresh (X)
            Tag.NoMDEntries: [
                Tag.MDEntryType,
                Tag.MDEntryPx,
                Tag.MDEntrySize,
                Tag.MDEntryDate,
                Tag.MDEntryTime,
                Tag.MDUpdateAction,
                Tag.OpenCloseSettlFlag,
                Tag.NumberOfOrders,
                Tag.MDEntryPositionNo,
            ],  # Market data
        }
    }
}
