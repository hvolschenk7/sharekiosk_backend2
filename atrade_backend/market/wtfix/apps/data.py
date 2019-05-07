import uuid
from datetime import date, datetime

from unsync import unsync
from wtfix.apps.base import MessageTypeHandlerApp, on
from wtfix.apps.sessions import ClientSessionApp
from wtfix.apps.store import BaseStore
from wtfix.core.exceptions import TagNotFound
from wtfix.message.collections import Group
from wtfix.message.message import generic_message_factory
from wtfix.protocol.common import MsgType, Tag

from atrade_backend.core import utils
from atrade_backend.market import tasks
from atrade_backend.market.models import MarketDataEntry


class MarketDataServerApp(MessageTypeHandlerApp):

    name = "market_data_server"

    BATCH_SIZE = 50

    def __init__(self, name, *args, **kwargs):
        super().__init__(name, *args, **kwargs)

        self._security_definitions = []
        self._historical_market_data = []
        self._security_req_id = None

        self._session_app = None

    @unsync
    async def initialize(self, *args, **kwargs):
        self._session_app = self.pipeline.apps[
            ClientSessionApp.name
        ]  # Micro-optimization: store local reference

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

            # Update security definitions in the database.
            message_keys = [
                BaseStore.get_key(
                    self._session_app.session_id,
                    self._session_app.target,
                    definition[0],
                )
                for definition in self._security_definitions
            ]

            for batch_keys in utils.chunks(
                message_keys, MarketDataServerApp.BATCH_SIZE
            ):
                tasks.save_security_definitions.send(*batch_keys)

            for _, security_id in self._security_definitions:
                # Get latest market data for each security.
                await self.send_historical_market_data_request(security_id)
                await self.send_market_data_request(security_id)

        else:
            # Queue security definition until all have been received
            self._security_definitions.append(
                (message.seq_num, str(message.SecurityID))
            )

        return message

    @unsync
    @on(MsgType.MarketDataSnapshotFullRefresh)
    async def on_market_data_snapshot_full_refresh(self, message):
        message_key = BaseStore.get_key(
            self._session_app.session_id, self._session_app.target, message.seq_num
        )
        try:
            if str(message.SubscriptionRequestType) == "h":
                try:
                    if bool(message[9961]) is True:  # Custom Argo 'IsLast' tag
                        # Full history received - done
                        keys = (
                            self._historical_market_data
                            if self._historical_market_data
                            else [message_key]
                        )
                        for batch_keys in utils.chunks(
                            keys, MarketDataServerApp.BATCH_SIZE
                        ):
                            tasks.save_market_data_history.send(*batch_keys)

                        self._historical_market_data.clear()
                    else:
                        self._historical_market_data.append(message_key)
                except TagNotFound:
                    # Not the last history record, continue
                    self._historical_market_data.append(message_key)

        except TagNotFound as e:
            if e.tag == Tag.SubscriptionRequestType:
                tasks.save_market_data_snapshot.send(message_key)
            else:
                raise e

        return message

    @unsync
    @on(MsgType.MarketDataIncrementalRefresh)
    async def on_market_data_snapshot_incremental_refresh(self, message):
        message_key = BaseStore.get_key(
            self._session_app.session_id, self._session_app.target, message.seq_num
        )
        tasks.save_market_data_snapshot.send(message_key)

        return message

    @unsync
    @on(MsgType.SecurityStatus)
    async def on_security_status(self, message):
        message_key = BaseStore.get_key(
            self._session_app.session_id, self._session_app.target, message.seq_num
        )
        tasks.save_security_trading_status.send(message_key)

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

        self.send(request)  # Non-blocking send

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
            (Tag.MarketDepth, 0),  # Full book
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

        self.send(request)  # Non-blocking send

    @unsync
    async def send_market_data_request(self, security_id):

        request = generic_message_factory(
            (Tag.MsgType, MsgType.MarketDataRequest),
            (Tag.MDReqID, uuid.uuid4().hex),
            (Tag.SubscriptionRequestType, 1),  # Snapshot + updates
            (Tag.MarketDepth, 0),  # Full book
            (Tag.MDUpdateType, 1),
            (Tag.AggregatedBook, True),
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

        self.send(request)  # Non-blocking send

    @unsync
    async def send_market_data_subscribe_request(self, security_id):

        request = generic_message_factory(
            (Tag.MsgType, MsgType.MarketDataRequest),
            (Tag.MDReqID, uuid.uuid4().hex),
            (Tag.SubscriptionRequestType, "u"),  # Updates only (subscribe)
            (Tag.MarketDepth, 10),
            (Tag.MDUpdateType, 1),
            (Tag.AggregatedBook, True),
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

        self.send(request)  # Non-blocking send
