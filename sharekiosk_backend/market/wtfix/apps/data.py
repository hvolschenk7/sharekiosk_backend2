import asyncio

import aioredis
from django.conf import settings
from wtfix.apps.base import MessageTypeHandlerApp, on
from wtfix.apps.brokers import RedisPubSubApp
from wtfix.apps.sessions import ClientSessionApp
from wtfix.apps.store import BaseStore
from wtfix.core.exceptions import TagNotFound, ValidationError
from wtfix.conf import settings as wtfix_settings
from wtfix.protocol.contextlib import connection

from sharekiosk_backend.market import tasks
from sharekiosk_backend.market.models import Security
from sharekiosk_backend.market.wtfix.message.data import (
    market_data_request_message_factory,
    security_definition_request_message_factory,
)


logger = wtfix_settings.logger

class MarketDataServerApp(MessageTypeHandlerApp):

    name = "market_data_server"

    def __init__(self, name, *args, **kwargs):
        super().__init__(name, *args, **kwargs)

        self._security_req_id = None
        self._session_app = None
        self.redis_task_queue = None

    async def initialize(self, *args, **kwargs):
        self._session_app = self.pipeline.apps[
            ClientSessionApp.name
        ]  # Micro-optimization: store local reference

        self.redis_task_queue = await aioredis.create_redis_pool(
            settings.REDIS_TASK_QUEUE_URI
        )

    def none_check(self, value):
        if value is None:
            return False
        return True

    def output_value(self, output_message, str_message=None):
        if str_message is None:
            str_message = "The MsgType is:"
        else:
            str_message = "The MsgType from "+str_message+"is:"
        logger.info(str_message, output_message)

    def get_queue_key(self, *message_types: str) -> str:
        return f"wtfix-queue:{self._session_app.session_id}:{self._session_app.target}:{self.name}:{message_types}"

    @on(connection.protocol.MsgType.Logon)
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

    @on(connection.protocol.MsgType.SecurityDefinition)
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
        self.output_value(connection.protocol.MsgType, "on_security_definition")
        queue_key = self.get_queue_key(connection.protocol.MsgType.SecurityDefinition)

        if message.SecurityID == "#END":
            # All securities received - done
            self._security_req_id = None

            # Update security definitions in the database.
            tasks.process_security_definition_messages.send_with_options(
                args=(queue_key, connection.name)
            )

        else:
            # Queue security definition until all have been received
            with await self.redis_task_queue as conn:
                await conn.execute("rpush", queue_key, message_key)

        return message

    @on(connection.protocol.MsgType.MarketDataSnapshotFullRefresh)
    async def on_market_data_snapshot_full_refresh(self, message):
        self.output_value(connection.protocol.MsgType, "on_market_data_snapshot_full_refresh")
        queue_key = self.get_queue_key(
            connection.protocol.MsgType.MarketDataSnapshotFullRefresh,
            connection.protocol.MsgType.MarketDataIncrementalRefresh,
        )
        try:
            if str(message.SubscriptionRequestType) == "h":
                # Historical market data messages do not have the same structure as regular
                # market data updates - enqueue them separately
                await self._handle_historical_market_data_message(
                    f"{queue_key} (historical)", message
                )
            else:
                await self._handle_market_data_message(queue_key, message)

        except TagNotFound as e:
            # Not historical data, message can be processed immediately
            if e.tag == connection.protocol.Tag.SubscriptionRequestType:
                await self._handle_market_data_message(queue_key, message)
            else:
                # Unexpected, re-raise.
                raise e

        return message

    async def _handle_historical_market_data_message(self, queue_key, message):
        message_key = BaseStore.get_key(
            self._session_app.session_id, self._session_app.target, message.seq_num
        )

        with await self.redis_task_queue as conn:
            await conn.execute("rpush", queue_key, message_key)

        try:
            # Historical data, wait for full set
            if bool(message[9961]) is True:  # Custom Argo 'IsLast' tag
                # Full history received - done
                tasks.process_historical_market_data_messages.send_with_options(
                    args=(queue_key, connection.name)
                )
        except TagNotFound:
            # Not the last history record, continue
            pass

    async def _handle_market_data_message(self, queue_key, message):
        message_key = BaseStore.get_key(
            self._session_app.session_id, self._session_app.target, message.seq_num
        )

        # Add the message to the redis queue
        with await self.redis_task_queue as conn:
            await conn.execute("rpush", queue_key, message_key)

        # Kick off a task to process the queue
        tasks.process_market_data_messages.send_with_options(
            args=(queue_key, connection.name)
        )

    @on(connection.protocol.MsgType.MarketDataIncrementalRefresh)
    async def on_market_data_snapshot_incremental_refresh(self, message):
        message_key = BaseStore.get_key(
            self._session_app.session_id, self._session_app.target, message.seq_num
        )
        self.output_value(connection.protocol.MsgType, "on_market_data_snapshot_incremental_refresh")

        queue_key = self.get_queue_key(
            connection.protocol.MsgType.MarketDataSnapshotFullRefresh,
            connection.protocol.MsgType.MarketDataIncrementalRefresh,
        )

        # Add the message to the redis queue
        with await self.redis_task_queue as conn:
            await conn.execute("rpush", queue_key, message_key)

        # Kick off a task to process the queue
        tasks.process_market_data_messages.send_with_options(
            args=(queue_key, connection.name)
        )

        return message

    @on(connection.protocol.MsgType.SecurityStatus)
    async def on_security_status(self, message):
        message_key = BaseStore.get_key(
            self._session_app.session_id, self._session_app.target, message.seq_num
        )
        self.output_value(connection.protocol.MsgType, "on_security_status")
        queue_key = self.get_queue_key(connection.protocol.MsgType.SecurityStatus)

        with await self.redis_task_queue as conn:
            await conn.execute("rpush", queue_key, message_key)

        tasks.process_security_trading_status_messages.send_with_options(
            args=(queue_key, connection.name)
        )

        return message

    async def send_security_definition_request(self, symbol="^.*$", req_id=None):
        request_msg = security_definition_request_message_factory(
            symbol=symbol, req_id=req_id
        )

        self._security_req_id = str(request_msg.SecurityReqID)

        asyncio.create_task(self.send(request_msg))  # Non-blocking send

    async def send_market_data_request(self, security_id):
        request_msg = market_data_request_message_factory(security_id)

        asyncio.create_task(self.send(request_msg))  # Non-blocking send

    async def stop(self, *args, **kwargs):
        self.redis_task_queue.close()
        await self.redis_task_queue.wait_closed()  # Closing all open connections

        await super().stop(*args, **kwargs)


class MarketDataRedisPubSubApp(RedisPubSubApp):
    """
    Creates a Redis channel for sending messages to the Market Data Server
    """

    SEND_CHANNEL = f"channel:send:{MarketDataServerApp.name}"
