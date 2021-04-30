import asyncio
import os

import aioredis
from django.conf import settings
from wtfix.apps.base import MessageTypeHandlerApp, on
from wtfix.apps.brokers import RedisPubSubApp
from wtfix.apps.sessions import ClientSessionApp
from wtfix.apps.store import BaseStore
from wtfix.conf import settings as wtfix_settings

from wtfix.core.exceptions import TagNotFound
from wtfix.protocol.contextlib import connection

from sharekiosk_backend.market import tasks
from sharekiosk_backend.market.wtfix.message.orders import (
    mass_status_request_message_factory,
    trade_capture_report_request_message_factory,
)

logger = wtfix_settings.logger


class OrderManagementServerApp(MessageTypeHandlerApp):

    name = "order_management_server"

    def __init__(self, name, *args, **kwargs):
        super().__init__(name, *args, **kwargs)

        self._session_app = None
        self.redis_task_queue = None

    async def initialize(self, *args, **kwargs):
        self._session_app = self.pipeline.apps[
            ClientSessionApp.name
        ]  # Micro-optimization: store local reference

        self.redis_task_queue = await aioredis.create_redis_pool(
            settings.REDIS_TASK_QUEUE_URI
        )

        for filename in [
            "audit_errors_avg_px.txt",
            "audit_errors_last_px.txt",
            "audit_errors_price.txt",
            "audit_errors_no_price.txt",
            "audit_errors_no_fix_msg.txt",
        ]:
            try:
                os.remove(filename)
            except FileNotFoundError:
                # File does not exist - skip deletion
                pass

        settings.REDIS_TASK_QUEUE.set(tasks.MASS_REQUEST_RUN_COUNT_KEY, 0)
        settings.REDIS_TASK_QUEUE.delete(tasks.MASS_REQUEST_ORDER_IDS_MSG_RECEIVED_KEY)

    def get_queue_key(self, *message_types: str) -> str:
        return f"wtfix-queue:{self._session_app.session_id}:{self._session_app.target}:{self.name}:{message_types}"

    @on(connection.protocol.MsgType.Logon)
    async def on_logon(self, message):
        if not self.pipeline.apps[ClientSessionApp.name].is_resumed:
            # New session - refresh all orders.
            await self.send_mass_status_request()

            # Also do mass trade capture report request
            await self.send_trade_capture_report_request()
        return message

    @on(connection.protocol.MsgType.ExecutionReport)
    async def on_execution_report(self, message):
        message_key = BaseStore.get_key(
            self._session_app.session_id, self._session_app.target, message.seq_num
        )

        queue_key = self.get_queue_key(connection.protocol.MsgType.ExecutionReport)

        if connection.protocol.Tag.MassStatusReqID in message:
            # Busy processing a mass status update
            try:
                if bool(message.LastRptRequested) is True:
                    # All statuses received - start processing....
                    logger.debug(f"{self.name}: All status updates received!")

                    # tasks.process_execution_report_messages.send_with_options(
                    #     args=(queue_key, connection.name)
                    # )
                    tasks.process_execution_report_messages(queue_key, connection.name)

                    return message

            except TagNotFound:
                # There must be more messages in this mass status update, continue
                pass

            with await self.redis_task_queue as conn:
                await conn.execute("rpush", queue_key, message_key)
            logger.debug(
                f"{self.name}: Queueing status update {message.seq_num} until all updates "
                f"have been received..."
            )
        else:
            # Individual execution report, process immediately
            with await self.redis_task_queue as conn:
                await conn.execute("rpush", queue_key, message_key)

            # tasks.process_execution_report_messages.send_with_options(
            #     args=(queue_key, connection.name)
            # )
            tasks.process_execution_report_messages(queue_key, connection.name)

        return message

    @on(connection.protocol.MsgType.OrderCancelReject)
    async def on_order_cancel_reject(self, message):
        message_key = BaseStore.get_key(
            self._session_app.session_id, self._session_app.target, message.seq_num
        )

        tasks.process_cancellation_rejection.send_with_options(
            args=(message_key, connection.name)
        )

        return message

    async def send_mass_status_request(self, req_id=None):
        request_msg = mass_status_request_message_factory(req_id=req_id)

        asyncio.create_task(self.send(request_msg))  # Non-blocking send

    async def send_trade_capture_report_request(self, req_id=None):
        request_msg = trade_capture_report_request_message_factory(req_id=req_id)
        asyncio.create_task(self.send(request_msg))  # Non-blocking send

    async def stop(self, *args, **kwargs):
        self.redis_task_queue.close()
        await self.redis_task_queue.wait_closed()  # Closing all open connections

        await super().stop(*args, **kwargs)


class OrderManagementRedisPubSubApp(RedisPubSubApp):
    """
    Creates a Redis channel for sending messages to the Order Management Server
    """

    SEND_CHANNEL = f"channel:send:{OrderManagementServerApp.name}"
