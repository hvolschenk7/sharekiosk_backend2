import base64
import pickle
import uuid

import requests
from wtfix.apps.base import MessageTypeHandlerApp, on
from wtfix.message.admin import TestRequestMessage
from wtfix.message.message import generic_message_factory
from wtfix.protocol.common import MsgType, Tag

from atrade_backend.market import tasks


class TradeCaptureApp(MessageTypeHandlerApp):

    name = "trade_capture"

    @on(MsgType.Logon)
    def on_logon(self, message):
        # self.send_trade_capture_report_request()
        self.send_test_message()
        return message

    def send_test_message(self):
        pickled = pickle.dumps(TestRequestMessage("TEST123"))
        pickled_b64 = base64.b64encode(pickled)

        requests.post("http://localhost:5000/send", data={"message": pickled_b64})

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
        tasks.update_market_order.send(message)

        return message
