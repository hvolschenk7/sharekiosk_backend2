import uuid
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from wtfix.message.message import generic_message_factory, FIXMessage
from wtfix.protocol.common import Tag, MsgType


def mass_status_request_message_factory(req_id: str = None) -> FIXMessage:
    if req_id is None:
        req_id = uuid.uuid4().hex

    # Only request status updates for the last four weeks
    date_filter = int((timezone.now() - timedelta(weeks=4)).timestamp())
    mass_status_req_id = f"{req_id}|{date_filter}"

    request_msg = generic_message_factory(
        (Tag.MsgType, MsgType.OrderMassStatusRequest),
        (Tag.Account, "*"),
        (Tag.ExDestination, settings.EX_DESTINATION),
        (Tag.MassStatusReqID, mass_status_req_id),
        (Tag.MassStatusReqType, 7),  # All securities
    )

    return request_msg


def trade_capture_report_request_message_factory(req_id: str = None) -> FIXMessage:
    if req_id is None:
        req_id = uuid.uuid4().hex

    # Only request trade capture reports from the last four weeks
    date_filter = int((timezone.now() - timedelta(weeks=4)).timestamp())
    req_id = f"{req_id}|{date_filter}"

    request_msg = generic_message_factory(
        (Tag.MsgType, MsgType.TradeCaptureReportRequest),
        (Tag.Account, "*"),
        (Tag.ExDestination, settings.EX_DESTINATION),
        (Tag.TradeRequestID, req_id),
        (Tag.TradeRequestType, 0),  # All securities
    )

    return request_msg
