import uuid

from wtfix.apps.base import MessageTypeHandlerApp, on
from wtfix.core import encoders
from wtfix.core.exceptions import TagNotFound
from wtfix.message.message import generic_message_factory
from wtfix.protocol.common import MsgType, Tag

from atrade_backend.market import tasks


class OrderManagementServerApp(MessageTypeHandlerApp):

    name = "order_management_server"

    def __init__(self, name, *args, **kwargs):
        super().__init__(name, *args, **kwargs)

        self._security_definitions = []
        self._mass_status_req_id = None

    @on(MsgType.Logon)
    def on_logon(self, message):
        self.send_mass_status_request()
        return message

    def send_trade_capture_report_request(self, req_id=None):
        if req_id is None:
            req_id = uuid.uuid4().hex

        request = generic_message_factory(
            (Tag.MsgType, MsgType.TradeCaptureReportRequest),
            (Tag.Account, "*"),
            (Tag.ExDestination, "4AXT Showcase"),
            (Tag.TradeRequestID, req_id),
            (Tag.TradeRequestType, 0),  # All securities
        )

        self.pipeline.send(request)

    def send_mass_status_request(self, req_id=None):
        if req_id is None:
            req_id = uuid.uuid4().hex

        self._mass_status_req_id = req_id

        request = generic_message_factory(
            (Tag.MsgType, MsgType.OrderMassStatusRequest),
            (Tag.Account, "*"),
            (Tag.ExDestination, "4AXT Showcase"),
            (Tag.MassStatusReqID, req_id),
            (Tag.MassStatusReqType, 7),  # All securities
        )

        self.pipeline.send(request)

    @on(MsgType.ExecutionReport)
    def on_execution_report(self, message):
        if self._mass_status_req_id:
            # Busy processing a mass status update
            try:
                if message.MassStatusReqID == self._mass_status_req_id:
                    # Part of a response to the mass status update request that was submitted at logon.
                    if bool(message.LastRptRequested) is True:
                        # All statuses received - done
                        self._mass_status_req_id = None
                        self.send_trade_capture_report_request()
                    else:
                        # Update security status
                        tasks.process_status_update.send(encoders.to_json(message))
            except TagNotFound:
                # Not part of the mass status request
                tasks.process_execution_report.send(encoders.to_json(message))
        else:
            # Normal execution report
            # TODO: should these be queued if a mass status update is being processed?
            tasks.process_execution_report.send(encoders.to_json(message))

        return message
