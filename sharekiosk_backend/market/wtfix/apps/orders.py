import logging
import uuid
from datetime import timedelta

from django.conf import settings
from django.utils import timezone
from unsync import unsync
from wtfix.apps.base import MessageTypeHandlerApp, on
from wtfix.apps.sessions import ClientSessionApp
from wtfix.apps.store import BaseStore
from wtfix.core.exceptions import TagNotFound
from wtfix.message.message import generic_message_factory
from wtfix.protocol.common import MsgType, Tag

from sharekiosk_backend.core import utils
from sharekiosk_backend.market import tasks


logger = logging.getLogger(__name__)


class OrderManagementServerApp(MessageTypeHandlerApp):

    name = "order_management_server"

    BATCH_SIZE = 50

    def __init__(self, name, *args, **kwargs):
        super().__init__(name, *args, **kwargs)

        self._status_updates = []
        self._execution_reports = []
        self._mass_status_req_id = None

        self._session_app = None

    @unsync
    async def initialize(self, *args, **kwargs):
        self._session_app = self.pipeline.apps[
            ClientSessionApp.name
        ]  # Micro-optimization: store local reference

    @unsync
    @on(MsgType.Logon)
    async def on_logon(self, message):
        if not self.pipeline.apps[ClientSessionApp.name].is_resumed:
            # New session - refresh all orders.
            await self.send_mass_status_request()
        return message

    @unsync
    async def send_trade_capture_report_request(self, req_id=None):
        if req_id is None:
            req_id = uuid.uuid4().hex

        # Only request trade capture reports from the last four weeks
        date_filter = int((timezone.now() - timedelta(weeks=4)).timestamp())
        req_id = f"{req_id}|{date_filter}"

        request = generic_message_factory(
            (Tag.MsgType, MsgType.TradeCaptureReportRequest),
            (Tag.Account, "*"),
            (Tag.ExDestination, settings.EX_DESTINATION),
            (Tag.TradeRequestID, req_id),
            (Tag.TradeRequestType, 0),  # All securities
        )

        self.send(request)  # Non-blocking send

    @unsync
    async def send_mass_status_request(self, req_id=None):
        if req_id is None:
            req_id = uuid.uuid4().hex

        # Only request status updates for the last four weeks
        date_filter = int((timezone.now() - timedelta(weeks=4)).timestamp())
        self._mass_status_req_id = f"{req_id}|{date_filter}"

        request = generic_message_factory(
            (Tag.MsgType, MsgType.OrderMassStatusRequest),
            (Tag.Account, "*"),
            (Tag.ExDestination, settings.EX_DESTINATION),
            (Tag.MassStatusReqID, self._mass_status_req_id),
            (Tag.MassStatusReqType, 7),  # All securities
        )

        self.send(request)  # Non-blocking send

    @unsync
    @on(MsgType.ExecutionReport)
    async def on_execution_report(self, message):
        message_key = BaseStore.get_key(
            self._session_app.session_id, self._session_app.target, message.seq_num
        )

        if self._mass_status_req_id:
            # Busy processing a mass status update
            try:
                if str(message.MassStatusReqID) == self._mass_status_req_id:
                    # Part of a response to the mass status update request that was submitted at logon.
                    if bool(message.LastRptRequested) is True:
                        # All statuses received - done
                        logger.debug(f"{self.name}: All status updates received!")

                        self._mass_status_req_id = None

                        if len(self._status_updates) > 0:
                            logger.debug(
                                f"{self.name}: Processing {len(self._status_updates)} status updates..."
                            )

                        for batch_keys in utils.chunks(
                            self._status_updates, OrderManagementServerApp.BATCH_SIZE
                        ):
                            tasks.process_status_updates.send_with_options(
                                args=tuple(batch_keys), log_failures=True
                            )

                        self._status_updates.clear()

                        if len(self._execution_reports) > 0:
                            logger.debug(
                                f"{self.name}: Processing {len(self._execution_reports)} queued ExecutionReports..."
                            )

                        for key in self._execution_reports:
                            tasks.process_execution_report.send_with_options(
                                args=(key,), log_failures=True
                            )

                        self._execution_reports.clear()

                        if not self.pipeline.apps[ClientSessionApp.name].is_resumed:
                            # New session, also do mass trade capture report request
                            await self.send_trade_capture_report_request()

                    else:
                        # Queue status updates until all have been received
                        self._status_updates.append(message_key)
                        logger.debug(
                            f"{self.name}: Queueing status update {message.seq_num} until all updates "
                            f"have been received..."
                        )

            except TagNotFound:
                # Not part of the mass status request, queue for processing
                logger.debug(
                    f"{self.name}: Queueing ExecutionReport {message.seq_num} while mass status update is in "
                    f"progress..."
                )
                self._execution_reports.append(message_key)
        else:
            # Normal execution report
            tasks.process_execution_report.send_with_options(
                args=(message_key,), log_failures=True
            )

        return message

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
