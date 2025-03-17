import os

import aioredis
from asgiref.sync import sync_to_async
from django.conf import settings
from wtfix.apps.base import MessageTypeHandlerApp, on
from wtfix.apps.sessions import ClientSessionApp
from wtfix.apps.store import BaseStore
from wtfix.conf import settings as wtfix_settings

from wtfix.core.exceptions import TagNotFound
from wtfix.protocol.contextlib import connection

from sharekiosk_backend.market import tasks

logger = wtfix_settings.logger


class FixMessageAuditApp(MessageTypeHandlerApp):

    name = "fix_message_audit"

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

        queue_key = self.get_queue_key(connection.protocol.MsgType.ExecutionReport)
        settings.REDIS_TASK_QUEUE.set(self.get_run_count_key(queue_key), 0)
        settings.REDIS_TASK_QUEUE.delete(self.get_order_ids_msg_received_key(queue_key))

    def get_queue_key(self, *message_types: str) -> str:
        return f"wtfix-queue:{self._session_app.session_id}:{self._session_app.target}:{self.name}:{message_types}"

    def get_run_count_key(self, queue_key: str) -> str:
        # Counter for confirming that we have received responses to both the Order Mass Status Request Message (AF) and
        # Trade Capture Report Message (AE) messages
        key = queue_key.rsplit(":", maxsplit=1)[0]
        return f"{key}:mass_request_run_count"

    def get_order_ids_msg_received_key(self, queue_key: str) -> str:
        # List of Order IDs that have been received in response to messages types AF and AE issued by
        # `order_management_server` app.
        key = queue_key.rsplit(":", maxsplit=1)[0]
        return f"{key}:order_ids_msg_received"

    @on(connection.protocol.MsgType.ExecutionReport)
    async def on_execution_report(self, message):
        message_key = BaseStore.get_key(
            self._session_app.session_id, self._session_app.target, message.seq_num
        )

        queue_key = self.get_queue_key(connection.protocol.MsgType.ExecutionReport)
        mass_request_run_count_key = self.get_run_count_key(queue_key)
        order_ids_msg_received_key = self.get_order_ids_msg_received_key(queue_key)

        if connection.protocol.Tag.MassStatusReqID in message:
            # Busy processing a mass status update
            try:
                if bool(message.LastRptRequested) is True:
                    # All statuses received - start processing....
                    logger.debug(f"{self.name}: Starting FIX audit message...")

                    await sync_to_async(tasks.audit_execution_report_messages.send_with_options)(
                        args=(
                            queue_key,
                            mass_request_run_count_key,
                            order_ids_msg_received_key,
                            connection.name,
                        )
                    )
                    # tasks.audit_execution_report_messages(
                    #     queue_key,
                    #     mass_request_run_count_key,
                    #     order_ids_msg_received_key,
                    #     connection.name,
                    # )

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

            await sync_to_async(tasks.audit_execution_report_messages.send_with_options)(
                args=(
                    queue_key,
                    mass_request_run_count_key,
                    order_ids_msg_received_key,
                    connection.name,
                ),
            )
            # tasks.audit_execution_report_messages(
            #     queue_key,
            #     mass_request_run_count_key,
            #     order_ids_msg_received_key,
            #     connection.name,
            # )

        return message

    async def stop(self, *args, **kwargs):
        self.redis_task_queue.close()
        await self.redis_task_queue.wait_closed()  # Closing all open connections

        await super().stop(*args, **kwargs)
