import uuid

from wtfix.apps.base import MessageTypeHandlerApp, on
from wtfix.core import encoders
from wtfix.message.message import generic_message_factory
from wtfix.protocol.common import MsgType, Tag

from atrade_backend.market import tasks


class TradeCaptureApp(MessageTypeHandlerApp):

    name = "trade_capture"

    @on(MsgType.Logon)
    def on_logon(self, message):
        self.send_trade_capture_report_request()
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

    @on(MsgType.ExecutionReport)
    def on_execution_report(self, message):
        # tasks.process_order_update.send(encoders.to_json(message))
        tasks.process_order_update(encoders.to_json(message))

        return message
