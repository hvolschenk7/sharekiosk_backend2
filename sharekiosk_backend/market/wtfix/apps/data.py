import redis
from unsync import unsync
from wtfix.apps.base import MessageTypeHandlerApp, on
from wtfix.apps.brokers import RedisPubSubApp
from wtfix.apps.sessions import ClientSessionApp
from wtfix.apps.store import BaseStore
from wtfix.conf import settings as wtfix_settings
from wtfix.core.exceptions import TagNotFound, ValidationError
from wtfix.protocol.common import MsgType, Tag

from sharekiosk_backend.market import tasks
from sharekiosk_backend.market.models import Security
from sharekiosk_backend.market.wtfix.message.data import (
    market_data_request_message_factory,
    security_definition_request_message_factory,
)


class MarketDataServerApp(MessageTypeHandlerApp):

    name = "market_data_server"

    redis_ = redis.Redis.from_url(wtfix_settings.REDIS_URI)

    def __init__(self, name, *args, **kwargs):
        super().__init__(name, *args, **kwargs)

        self._security_req_id = None
        self._session_app = None

    @unsync
    async def initialize(self, *args, **kwargs):
        self._session_app = self.pipeline.apps[
            ClientSessionApp.name
        ]  # Micro-optimization: store local reference

    def get_queue_key(self, *message_types: str) -> str:
        return f"wtfix-queue({self._session_app.session_id}:{self._session_app.target}:{self.name}:{message_types}"

    @unsync
    @on(MsgType.Logon)
    async def on_logon(self, message):
        if not self.pipeline.apps[ClientSessionApp.name].is_resumed:
            # New session - refresh security definitions.
            await self.send_security_definition_request()

        else:
            # Subscribe to updates for known securities
            for security_id in Security.objects.values_list("id", flat=True).all():
                # Get latest market data for each security.
                await self.send_market_data_request(security_id)

        return message

    @unsync
    @on(MsgType.SecurityDefinition)
    async def on_security_definition(self, message):
        security_req_id = str(message.SecurityReqID)

        if security_req_id != self._security_req_id:
            raise ValidationError(
                f"{self.name}: Unexpected security request id '{security_req_id}'. "
                f"Busy with {self._security_req_id} ({message})."
            )

        message_key = BaseStore.get_key(
            self._session_app.session_id, self._session_app.target, message.seq_num
        )
        queue_key = self.get_queue_key(MsgType.SecurityDefinition)

        if message.SecurityID == "#END":
            # All securities received - done
            self._security_req_id = None

            # Update security definitions in the database.
            tasks.process_security_definition_messages.send_with_options(
                args=(queue_key,), log_failures=True
            )

        else:
            # Queue security definition until all have been received
            self.redis_.rpush(queue_key, message_key)

        return message

    @unsync
    @on(MsgType.MarketDataSnapshotFullRefresh)
    async def on_market_data_snapshot_full_refresh(self, message):
        queue_key = self.get_queue_key(
            MsgType.MarketDataSnapshotFullRefresh, MsgType.MarketDataIncrementalRefresh
        )
        try:
            if str(message.SubscriptionRequestType) == "h":
                # Historical market data messages do not have the same structure as regular
                # market data updates - enqueue them separately
                self._handle_historical_market_data_message(
                    f"{queue_key} (historical)", message
                )
            else:
                self._handle_market_data_message(queue_key, message)

        except TagNotFound as e:
            # Not historical data, message can be processed immediately
            if e.tag == Tag.SubscriptionRequestType:
                self._handle_market_data_message(queue_key, message)
            else:
                # Unexpected, re-raise.
                raise e

        return message

    def _handle_historical_market_data_message(self, queue_key, message):
        message_key = BaseStore.get_key(
            self._session_app.session_id, self._session_app.target, message.seq_num
        )

        self.redis_.rpush(queue_key, message_key)
        try:
            # Historical data, wait for full set
            if bool(message[9961]) is True:  # Custom Argo 'IsLast' tag
                # Full history received - done
                tasks.process_historical_market_data_messages.send_with_options(
                    args=(queue_key,), log_failures=True
                )
        except TagNotFound:
            # Not the last history record, continue
            pass

    def _handle_market_data_message(self, queue_key, message):
        message_key = BaseStore.get_key(
            self._session_app.session_id, self._session_app.target, message.seq_num
        )

        # Add the message to the redis queue
        self.redis_.rpush(queue_key, message_key)

        # Kick off a task to process the queue
        tasks.process_market_data_messages.send_with_options(
            args=(queue_key,), log_failures=True
        )

    @unsync
    @on(MsgType.MarketDataIncrementalRefresh)
    async def on_market_data_snapshot_incremental_refresh(self, message):
        message_key = BaseStore.get_key(
            self._session_app.session_id, self._session_app.target, message.seq_num
        )

        queue_key = self.get_queue_key(
            MsgType.MarketDataSnapshotFullRefresh, MsgType.MarketDataIncrementalRefresh
        )

        # Add the message to the redis queue
        self.redis_.rpush(queue_key, message_key)

        # Kick off a task to process the queue
        tasks.process_market_data_messages.send_with_options(
            args=(queue_key,), log_failures=True
        )

        return message

    @unsync
    @on(MsgType.SecurityStatus)
    async def on_security_status(self, message):
        message_key = BaseStore.get_key(
            self._session_app.session_id, self._session_app.target, message.seq_num
        )
        queue_key = self.get_queue_key(MsgType.SecurityStatus)

        self.redis_.rpush(queue_key, message_key)

        tasks.process_security_trading_status_messages.send_with_options(
            args=(queue_key,), log_failures=True
        )

        return message

    @unsync
    async def send_security_definition_request(self, symbol="^.*$", req_id=None):
        request_msg = security_definition_request_message_factory(
            symbol=symbol, req_id=req_id
        )

        self._security_req_id = str(request_msg.SecurityReqID)

        self.send(request_msg)  # Non-blocking send

    @unsync
    async def send_market_data_request(self, security_id):
        request_msg = market_data_request_message_factory(
            security_id, connection_name="market_data"
        )

        self.send(request_msg)  # Non-blocking send


class MarketDataRedisPubSubApp(RedisPubSubApp):
    """
    Creates a Redis channel for sending messages to the Market Data Server
    """

    SEND_CHANNEL = f"channel:send:{MarketDataServerApp.name}"
