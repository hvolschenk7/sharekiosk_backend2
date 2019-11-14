import uuid
from datetime import timedelta

from django.conf import settings as django_settings
from django.utils import timezone
from wtfix.protocol.fix._44.spec import FIX44Protocol


from wtfix.message.message import generic_message_factory, FIXMessage


def mass_status_request_message_factory(req_id: str = None) -> FIXMessage:
    if req_id is None:
        req_id = uuid.uuid4().hex

    # Only request status updates for the last four weeks
    date_filter = int((timezone.now() - timedelta(weeks=4)).timestamp())
    mass_status_req_id = f"{req_id}|{date_filter}"

    request_msg = generic_message_factory(
        (FIX44Protocol.Tag.MsgType, FIX44Protocol.MsgType.OrderMassStatusRequest),
        (FIX44Protocol.Tag.Account, "*"),
        (FIX44Protocol.Tag.ExDestination, django_settings.EX_DESTINATION),
        (FIX44Protocol.Tag.MassStatusReqID, mass_status_req_id),
        (FIX44Protocol.Tag.MassStatusReqType, 7),  # All securities
    )

    return request_msg


def trade_capture_report_request_message_factory(req_id: str = None) -> FIXMessage:
    if req_id is None:
        req_id = uuid.uuid4().hex

    # Only request trade capture reports from the last four weeks
    date_filter = int((timezone.now() - timedelta(weeks=4)).timestamp())
    req_id = f"{req_id}|{date_filter}"

    request_msg = generic_message_factory(
        (FIX44Protocol.Tag.MsgType, FIX44Protocol.MsgType.TradeCaptureReportRequest),
        (FIX44Protocol.Tag.Account, "*"),
        (FIX44Protocol.Tag.ExDestination, django_settings.EX_DESTINATION),
        (FIX44Protocol.Tag.TradeRequestID, req_id),
        (FIX44Protocol.Tag.TradeRequestType, 0),  # All securities
    )

    return request_msg
