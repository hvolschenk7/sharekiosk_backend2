import logging

import redis
from unsync import unsync
from wtfix.apps.base import MessageTypeHandlerApp, on
from wtfix.apps.sessions import ClientSessionApp
from wtfix.apps.store import BaseStore
from wtfix.conf import settings as wtfix_settings

from wtfix.core.exceptions import TagNotFound, ValidationError
from wtfix.protocol.common import MsgType

from sharekiosk_backend.market import tasks
from sharekiosk_backend.market.wtfix.message.orders import (
    mass_status_request_message_factory,
    trade_capture_report_request_message_factory,
)

logger = logging.getLogger(__name__)


class OrderManagementServerApp(MessageTypeHandlerApp):

    name = "order_management_server"

    redis_ = redis.Redis.from_url(wtfix_settings.REDIS_URI)

    def __init__(self, name, *args, **kwargs):
        super().__init__(name, *args, **kwargs)

        self._mass_status_req_id = None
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
            # New session - refresh all orders.
            await self.send_mass_status_request()
        return message

    @unsync
    @on(MsgType.ExecutionReport)
    async def on_execution_report(self, message):
        queue_key = self.get_queue_key(MsgType.ExecutionReport)

        try:
            if self._mass_status_req_id:
                # Busy processing a mass status update
                msg_mass_status_req_id = str(message.MassStatusReqID)

                if msg_mass_status_req_id == self._mass_status_req_id:
                    await self._handle_mass_status_update_message(queue_key, message)
                else:
                    raise ValidationError(
                        f"{self.name}: Unexpected mass status request id '{msg_mass_status_req_id}'. "
                        f"Busy with {self._mass_status_req_id} ({message})."
                    )
            else:
                # Not busy with mass status update, process normal execution report
                self._handle_execution_report_message(queue_key, message)

        except TagNotFound:
            # Not part of the mass status request
            # TODO: Not sure how best to handle this: should we use data from the execution report or status update?
            logger.error(
                f"{self.name}: Received execution report while mass status update is in progress!"
            )
            self._handle_execution_report_message(queue_key, message)

        return message

    @unsync
    async def _handle_mass_status_update_message(self, queue_key, message):
        message_key = BaseStore.get_key(
            self._session_app.session_id, self._session_app.target, message.seq_num
        )
        # Part of a response to the mass status update request that was submitted at logon.
        if bool(message.LastRptRequested) is True:
            # All statuses received - done
            logger.debug(f"{self.name}: All status updates received!")

            self._mass_status_req_id = None

            tasks.process_execution_report_messages.send_with_options(
                args=(queue_key,), log_failures=True
            )

            if not self.pipeline.apps[ClientSessionApp.name].is_resumed:
                # New session, also do mass trade capture report request
                await self.send_trade_capture_report_request()

        else:
            # Queue status updates until all have been received
            self.redis_.rpush(queue_key, message_key)
            logger.debug(
                f"{self.name}: Queueing status update {message.seq_num} until all updates "
                f"have been received..."
            )

    def _handle_execution_report_message(self, queue_key, message, buffering=False):
        message_key = BaseStore.get_key(
            self._session_app.session_id, self._session_app.target, message.seq_num
        )
        # Queue for processing
        self.redis_.rpush(queue_key, message_key)

        if buffering:
            logger.debug(
                f"{self.name}: Queueing execution report {message.seq_num} while mass status update is in progress..."
            )
        else:
            tasks.process_execution_report_messages.send_with_options(
                args=(queue_key,), log_failures=True
            )

    @unsync
    @on(MsgType.OrderCancelReject)
    async def on_order_cancel_reject(self, message):
        message_key = BaseStore.get_key(
            self._session_app.session_id, self._session_app.target, message.seq_num
        )

        tasks.process_cancellation_rejection.send_with_options(
            args=(message_key,), log_failures=True
        )

        return message

    @unsync
    async def send_mass_status_request(self, req_id=None):
        request_msg = mass_status_request_message_factory(req_id=req_id)
        self._mass_status_req_id = str(request_msg.MassStatusReqID)

        self.send(request_msg)  # Non-blocking send

    @unsync
    async def send_trade_capture_report_request(self, req_id=None):
        request_msg = trade_capture_report_request_message_factory(req_id=req_id)
        self.send(request_msg)  # Non-blocking send
