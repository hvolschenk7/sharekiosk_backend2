import asyncio
import uuid
from datetime import date, datetime

from unsync import unsync
from wtfix.apps.base import MessageTypeHandlerApp, on
from wtfix.apps.sessions import ClientSessionApp
from wtfix.core import encoders
from wtfix.core.exceptions import TagNotFound
from wtfix.message.collections import Group
from wtfix.message.message import generic_message_factory
from wtfix.protocol.common import MsgType, Tag

from atrade_backend.market import tasks
from atrade_backend.market.models import MarketDataEntry


class MarketDataServerApp(MessageTypeHandlerApp):

    name = "market_data_server"

    def __init__(self, name, *args, **kwargs):
        super().__init__(name, *args, **kwargs)

        self._security_definitions = []
        self._security_req_id = None

    @unsync
    async def initialize(self, *args, **kwargs):
        if not self.pipeline.apps[ClientSessionApp.name].is_resumed:
            # New session - clear previous session's market data info
            MarketDataEntry.objects.all().delete()

    @unsync
    @on(MsgType.Logon)
    async def on_logon(self, message):
        if not self.pipeline.apps[ClientSessionApp.name].is_resumed:
            # New session - refresh security definitions.
            await self.send_security_definition_request()
        return message

    @unsync
    @on(MsgType.SecurityDefinition)
    async def on_security_definition(self, message):
        if (
            message.SecurityID == "#END"
            and message.SecurityReqID == self._security_req_id
        ):
            # All securities received - done
            self._security_req_id = None

            for security_id in self._security_definitions:
                # Get latest market data for each security.
                await self.send_historical_market_data_request(security_id)
                await self.send_market_data_request(security_id)

        else:
            self._security_definitions.append(str(message.SecurityID))

            # Update security definition in the database.
            tasks.save_security_definition.send(encoders.to_json(message))

        return message

    @unsync
    @on(MsgType.MarketDataSnapshotFullRefresh)
    async def on_market_data_snapshot_full_refresh(self, message):
        try:
            if str(message.SubscriptionRequestType) == "h":
                tasks.save_market_data_history.send(encoders.to_json(message))
        except TagNotFound as e:
            if e.tag == Tag.SubscriptionRequestType:
                tasks.save_market_data_snapshot.send(encoders.to_json(message))
            else:
                raise e

        return message

    @unsync
    @on(MsgType.MarketDataIncrementalRefresh)
    async def on_market_data_snapshot_incremental_refresh(self, message):
        tasks.save_market_data_snapshot.send(encoders.to_json(message))

        return message

    @unsync
    @on(MsgType.SecurityStatus)
    async def on_security_status(self, message):
        tasks.save_security_trading_status.send(encoders.to_json(message))
        return message

    @unsync
    async def send_security_definition_request(self, symbol=b"^.*$", req_id=None):
        if req_id is None:
            req_id = uuid.uuid4().hex

        self._security_req_id = req_id

        request = generic_message_factory(
            (Tag.MsgType, MsgType.SecurityDefinitionRequest),
            # (Tag.Symbol, symbol),
            (Tag.SecurityType, "CS"),
            (Tag.SecurityReqID, req_id),
            (Tag.SecurityRequestType, 3),  # List securities
        )

        asyncio.ensure_future(self.send(request), loop=unsync.loop)

    @unsync
    async def send_historical_market_data_request(
        self, security_id, from_date: datetime = None, to_date: datetime = None
    ):

        if from_date is None:
            from_date = datetime.combine(date(2015, 1, 1), datetime.min.time())

        if to_date is None:
            to_date = datetime.utcnow()

        request = generic_message_factory(
            (Tag.MsgType, MsgType.MarketDataRequest),
            (Tag.MDReqID, uuid.uuid4().hex),
            (Tag.SubscriptionRequestType, "h"),  # Historical request
            (Tag.MarketDepth, 0),
        )

        request.NoRelatedSym = Group(
            (Tag.NoRelatedSym, 1),
            (Tag.SecurityID, security_id),
            template=self.pipeline.settings.GROUP_TEMPLATES[Tag.NoRelatedSym],
        )

        request[Tag.NoMDEntryTypes] = Group(
            (Tag.NoMDEntryTypes, 2),
            (Tag.MDEntryType, 2),
            (Tag.MDEntryType, "h"),
            template=self.pipeline.settings.GROUP_TEMPLATES[Tag.NoMDEntries],
        )

        request[9956] = 1  # OHCL interval
        request[9957] = 4  # OHLC type = days
        request[9958] = int(from_date.timestamp())
        request[9959] = int(to_date.timestamp())
        request[9960] = 1  # Historical OHLC

        asyncio.ensure_future(self.send(request), loop=unsync.loop)

    @unsync
    async def send_market_data_request(self, security_id):

        request = generic_message_factory(
            (Tag.MsgType, MsgType.MarketDataRequest),
            (Tag.MDReqID, uuid.uuid4().hex),
            (Tag.SubscriptionRequestType, 1),  # Snapshot + updates
            (Tag.MarketDepth, 0),  # Full book
            (Tag.AggregatedBook, False),
        )

        request.NoRelatedSym = Group(
            (Tag.NoRelatedSym, 1),
            (Tag.SecurityID, security_id),
            template=self.pipeline.settings.GROUP_TEMPLATES[Tag.NoRelatedSym],
        )

        request.NoMDEntryTypes = Group(
            (Tag.NoMDEntryTypes, 10),
            # (Tag.MDEntryType, "l"),  # Previous close
            (Tag.MDEntryType, "2"),  # Last trade
            (Tag.MDEntryType, "7"),  # Trading session high
            (Tag.MDEntryType, "8"),  # Trading session low
            (Tag.MDEntryType, "B"),  # Total volume traded
            (Tag.MDEntryType, "D"),  # Best bid
            (Tag.MDEntryType, "F"),  # Best offer
            (Tag.MDEntryType, "0"),  # Bid
            (Tag.MDEntryType, "1"),  # Offer
            (Tag.MDEntryType, "X"),  # 52 week high
            (Tag.MDEntryType, "W"),  # 52 week low
            template=self.pipeline.settings.GROUP_TEMPLATES[Tag.NoMDEntries],
        )

        asyncio.ensure_future(self.send(request), loop=unsync.loop)
