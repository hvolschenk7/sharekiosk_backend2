import uuid

from datetime import timedelta

from django.conf import settings as django_settings

from django.utils import timezone
from wtfix.conf import settings as wtfix_settings
from wtfix.protocol.contextlib import connection, connection_manager

from wtfix.message.message import generic_message_factory, FIXMessage


def mass_status_request_message_factory(req_id: str = None) -> FIXMessage:
    with connection_manager("order_management"):
        if req_id is None:
            req_id = uuid.uuid4().hex

        # Check if we need to limit the amount of history that is retrieved.
        history_timeframe = wtfix_settings.ORDER_HISTORY_TIMEFRAME
        if history_timeframe:
            date_filter = int(
                (timezone.now() - timedelta(days=history_timeframe)).timestamp()
            )
            req_id = f"{req_id}|{date_filter}"

        request_msg = generic_message_factory(
            (
                connection.protocol.Tag.MsgType,
                connection.protocol.MsgType.OrderMassStatusRequest,
            ),
            (connection.protocol.Tag.Account, "*"),
            (connection.protocol.Tag.ExDestination, django_settings.    EX_DESTINATION),
            (connection.protocol.Tag.MassStatusReqID, req_id),
            (connection.protocol.Tag.MassStatusReqType, 7),  # All securities
        )

        return request_msg


def trade_capture_report_request_message_factory(req_id: str = None) -> FIXMessage:
    with connection_manager("order_management"):
        if req_id is None:
            req_id = uuid.uuid4().hex

        # Check if we need to limit the amount of history that is retrieved.
        history_timeframe = wtfix_settings.ORDER_HISTORY_TIMEFRAME
        if history_timeframe:
            date_filter = int(
                (timezone.now() - timedelta(days=history_timeframe)).timestamp()
            )
            req_id = f"{req_id}|{date_filter}"

        request_msg = generic_message_factory(
            (
                connection.protocol.Tag.MsgType,
                connection.protocol.MsgType.TradeCaptureReportRequest,
            ),
            (connection.protocol.Tag.Account, "*"),
            (connection.protocol.Tag.ExDestination, django_settings.EX_DESTINATION),
            (connection.protocol.Tag.TradeRequestID, req_id),
            (connection.protocol.Tag.TradeRequestType, 0),  # All securities
        )

        return request_msg
