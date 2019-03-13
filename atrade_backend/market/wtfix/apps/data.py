import uuid
from datetime import date, datetime

from unsync import unsync
from wtfix.apps.base import MessageTypeHandlerApp, on
from wtfix.core import encoders
from wtfix.core.exceptions import TagNotFound
from wtfix.message.fieldset import Group
from wtfix.message.message import generic_message_factory
from wtfix.protocol.common import MsgType, Tag

from atrade_backend.market import tasks
from atrade_backend.market.models import MarketDataEntry


class MarketDataServerApp(MessageTypeHandlerApp):

    name = "market_data_server"

    def __init__(self, name, *args, **kwargs):
        super().__init__(name, *args, **kwargs)

        self._security_definitions = dict()
        self._security_req_id = None

    @unsync
    async def initialize(self, *args, **kwargs):
        # Clear previous session's market data info
        MarketDataEntry.objects.all().delete()

    @on(MsgType.Logon)
    def on_logon(self, message):
        self.send_security_definition_request()
        return message

    @on(MsgType.SecurityDefinition)
    def on_security_definition(self, message):
        if (
            message[Tag.SecurityID] == "#END"
            and message[Tag.SecurityReqID] == self._security_req_id
        ):
            # All securities received - done
            self._security_req_id = None

            for symbol, security_id in self._security_definitions.items():
                # Get latest market data for each security.
                self.send_historical_market_data_request(security_id)
                self.send_market_data_request(security_id)

        else:
            self._security_definitions[message[Tag.Symbol].as_str] = message[
                Tag.SecurityID
            ].as_str
            # Update security definition in the database.
            tasks.save_security_definition.send(encoders.to_json(message))

        return message

    @on(MsgType.MarketDataSnapshotFullRefresh)
    def on_market_data_snapshot_full_refresh(self, message):
        try:
            if message.SubscriptionRequestType.as_str == "h":
                tasks.save_market_data_history.send(encoders.to_json(message))
        except TagNotFound as e:
            if e.tag == Tag.SubscriptionRequestType:
                tasks.save_market_data_snapshot.send(encoders.to_json(message))
            else:
                raise e

        return message

    @on(MsgType.MarketDataIncrementalRefresh)
    def on_market_data_snapshot_incremental_refresh(self, message):
        tasks.save_market_data_snapshot.send(encoders.to_json(message))

        return message

    @on(MsgType.SecurityStatus)
    def on_security_status(self, message):
        tasks.save_security_trading_status.send(encoders.to_json(message))
        return message

    def send_security_definition_request(self, symbol=b"^.*$", req_id=None):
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

        self.pipeline.send(request)

    def send_historical_market_data_request(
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

        request.set_group(
            Group(
                (Tag.NoRelatedSym, 1),
                (Tag.SecurityID, security_id),
                template=self.pipeline.settings.GROUP_TEMPLATES[Tag.NoRelatedSym],
            )
        )

        request.set_group(
            Group(
                (Tag.NoMDEntryTypes, 2),
                (Tag.MDEntryType, 2),
                (Tag.MDEntryType, "h"),
                template=self.pipeline.settings.GROUP_TEMPLATES[Tag.NoMDEntries],
            )
        )

        request[9956] = 1  # OHCL interval
        request[9957] = 4  # OHLC type = days
        request[9958] = int(from_date.timestamp())
        request[9959] = int(to_date.timestamp())
        request[9960] = 1  # Historical OHLC

        self.pipeline.send(request)

    def send_market_data_request(self, security_id):

        request = generic_message_factory(
            (Tag.MsgType, MsgType.MarketDataRequest),
            (Tag.MDReqID, uuid.uuid4().hex),
            (Tag.SubscriptionRequestType, 1),  # Snapshot + updates
            (Tag.MarketDepth, 0),  # Full book
            (Tag.AggregatedBook, False),
        )

        request.set_group(
            Group(
                (Tag.NoRelatedSym, 1),
                (Tag.SecurityID, security_id),
                template=self.pipeline.settings.GROUP_TEMPLATES[Tag.NoRelatedSym],
            )
        )

        request.set_group(
            Group(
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
        )

        self.pipeline.send(request)
