import datetime
from decimal import Decimal
from unittest import mock

import pytest
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from dramatiq.results import ResultError
from django.conf import settings
from pytz import utc
from wtfix.conf import settings as wtfix_settings
from wtfix.core import encoders
from wtfix.protocol.contextlib import connection as wtfix_connection, connection_manager

from sharekiosk_backend.clients.models import MarketOrder
from sharekiosk_backend.clients.tests.factories import MarketOrderFactory
from sharekiosk_backend.core import utils
from sharekiosk_backend.market.models import (
    Security,
    MarketData,
    SecurityTradingStatus,
    MarketDataEntry,
)
from sharekiosk_backend.market import tasks
from sharekiosk_backend.market.models_import_conflicts import ExecutionReport
from sharekiosk_backend.market.tests.factories import (
    SecurityFactory,
    MarketDataEntryFactory,
    SecurityTradingStatusFactory,
)
from sharekiosk_backend.registry.tests.factories import AccountFactory


@pytest.mark.django_db
def test_process_security_definition_messages_creates_db_instances(d_msg, request):
    request.addfinalizer(wtfix_settings.REDIS_WTFIX.flushall)
    request.addfinalizer(settings.REDIS_TASK_QUEUE.flushall)

    security_id = str(d_msg.SecurityID)

    try:
        Security.objects.get(id=security_id).delete()
    except Security.DoesNotExist:
        # Ok
        pass

    wtfix_settings.REDIS_WTFIX.set(
        "dummy_msg_key", encoders.to_json(d_msg)
    )  # Simulate message stored in MessageStore

    settings.REDIS_TASK_QUEUE.rpush(
        "dummy_queue_key", "dummy_msg_key"
    )  # Simulate adding the message to the processing queue

    with mock.patch(
        "sharekiosk_backend.market.tasks._submit_historical_market_data_request",
        return_value=1,
    ):
        with mock.patch(
            "sharekiosk_backend.market.tasks._submit_market_data_request",
            return_value=1,
        ):
            tasks.process_security_definition_messages(
                "dummy_queue_key", wtfix_connection.name
            )

    assert Security.objects.filter(id=security_id).exists()


@pytest.mark.django_db
def test_process_security_definition_messages_failure_rolls_back_queue(d_msg, request):

    request.addfinalizer(wtfix_settings.REDIS_WTFIX.flushall)
    request.addfinalizer(settings.REDIS_TASK_QUEUE.flushall)

    security_id = str(d_msg.SecurityID)

    try:
        Security.objects.get(id=security_id).delete()
    except Security.DoesNotExist:
        # Ok
        pass

    wtfix_settings.REDIS_WTFIX.set(
        "dummy_msg_key", encoders.to_json(d_msg)
    )  # Simulate message stored in MessageStore

    settings.REDIS_TASK_QUEUE.rpush(
        "dummy_queue_key", "dummy_msg_key"
    )  # Simulate adding the message to the processing queue

    with pytest.raises(ResultError):
        tasks.process_security_definition_messages(
            "dummy_queue_key", wtfix_connection.name
        )

    assert not Security.objects.filter(id=security_id).exists()

    assert (
        settings.REDIS_TASK_QUEUE.lindex("dummy_queue_key", 0).decode()
        == "dummy_msg_key"
    )


@pytest.mark.django_db
def test_process_security_trading_status_messages_creates_db_instances(
    sample_f_msg, request
):
    request.addfinalizer(wtfix_settings.REDIS_WTFIX.flushall)
    request.addfinalizer(settings.REDIS_TASK_QUEUE.flushall)

    security_id = str(sample_f_msg.SecurityID)

    SecurityFactory.create(
        id=security_id
    )  # Create the security instance that this status will be linked to.

    try:
        SecurityTradingStatus.objects.get(security__id=security_id).delete()
    except SecurityTradingStatus.DoesNotExist:
        # Ok
        pass

    wtfix_settings.REDIS_WTFIX.set(
        "dummy_msg_key", encoders.to_json(sample_f_msg)
    )  # Simulate message stored in MessageStore

    settings.REDIS_TASK_QUEUE.rpush(
        "dummy_queue_key", "dummy_msg_key"
    )  # Simulate adding the message to the processing queue

    tasks.process_security_trading_status_messages(
        "dummy_queue_key", wtfix_connection.name
    )
    assert SecurityTradingStatus.objects.filter(security__id=security_id).exists()


@pytest.mark.django_db(transaction=True)
def test_submit_new_single_order_does_not_submit_if_security_not_available_for_trading(
    user,
):
    trading_status = SecurityTradingStatusFactory.create(
        status=SecurityTradingStatus.TRADING_STATUS.closed
    )
    instruction = MarketOrderFactory.create(
        security=trading_status.security, status=MarketOrder.STATUS_CHOICES.pending
    )

    with pytest.raises(
        ResultError,
        match="Error submitting order '.*': Submission failed: Closed at .*",
    ):
        tasks.submit_new_single_order(instruction.id, user.broker_rep_id.registry_id)

    instruction.refresh_from_db()
    assert instruction.status == MarketOrder.STATUS_CHOICES.failed
    assert instruction.status_text.startswith("Submission failed: Closed at")


@pytest.mark.django_db(transaction=True)
def test_submit_order_cancel_request_does_not_submit_if_security_not_available_for_trading(
    user,
):
    trading_status = SecurityTradingStatusFactory.create(
        status=SecurityTradingStatus.TRADING_STATUS.closed
    )
    instruction = MarketOrderFactory.create(
        security=trading_status.security,
        status=MarketOrder.STATUS_CHOICES.request_cancel,
    )

    with pytest.raises(
        ResultError,
        match="Error cancelling order '.*': Cancellation failed: Closed at .*",
    ):
        tasks.submit_order_cancel_request(
            instruction.id, user.broker_rep_id.registry_id
        )

    instruction.refresh_from_db()
    assert instruction.status == MarketOrder.STATUS_CHOICES.failed
    assert instruction.status_text.startswith("Cancellation failed: Closed at")


@pytest.mark.django_db
def test_process_historical_market_data_messages_creates_db_instances(
    sample_w_historical_msg, request
):
    request.addfinalizer(wtfix_settings.REDIS_WTFIX.flushall)
    request.addfinalizer(settings.REDIS_TASK_QUEUE.flushall)

    security_id = str(sample_w_historical_msg.SecurityID)
    SecurityFactory.create(
        id=security_id
    )  # Create the security instance that this market data will be linked to.

    market_data = MarketData.objects.filter(security__id=security_id)
    market_data.all().delete()

    wtfix_settings.REDIS_WTFIX.set(
        "dummy_msg_key", encoders.to_json(sample_w_historical_msg)
    )  # Simulate message stored in MessageStore

    settings.REDIS_TASK_QUEUE.rpush(
        "dummy_queue_key", "dummy_msg_key"
    )  # Simulate adding the message to the processing queue

    tasks.process_historical_market_data_messages(
        "dummy_queue_key", wtfix_connection.name
    )
    assert market_data.all().count() == 46
    market_data.all().delete()


@pytest.mark.django_db(transaction=True)
def test_update_market_depth_new_creates_new_depth():
    security = SecurityFactory.create()
    market_data = MarketDataEntry.objects.filter(security_id=security.id)
    market_data.all().delete()

    fields = {
        "security": security,
        "entry_type": MarketDataEntry.TYPE_CHOICES.bid,
        "price": Decimal(1.23),
        "size": Decimal(100.00),
    }

    with transaction.atomic():
        for idx in range(3):
            fields["position_no"] = idx
            tasks._update_market_depth(
                MarketDataEntry.UPDATE_ACTION_CHOICES.new, fields
            )

    assert market_data.all().count() == 3
    market_data.all().delete()


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("position_no", range(4))
def test_update_market_depth_new_insert_entry(position_no):
    security = SecurityFactory.create()

    for idx in range(3):
        MarketDataEntryFactory.create(
            security=security,
            entry_type=MarketDataEntry.TYPE_CHOICES.bid,
            position_no=idx,
            price=utils.round_decimal(Decimal(1.23)),
            size=Decimal(100.00),
        )

    insert_field = {
        "security": security,
        "entry_type": MarketDataEntry.TYPE_CHOICES.bid,
        "position_no": position_no,
        "price": utils.round_decimal(Decimal(99.99)),
        "size": Decimal(100.00),
    }

    with transaction.atomic():
        tasks._update_market_depth(
            MarketDataEntry.UPDATE_ACTION_CHOICES.new, insert_field
        )

    assert MarketDataEntry.objects.filter(security_id=security.id).count() == 4
    assert MarketDataEntry.objects.get(
        security_id=security.id, position_no=position_no
    ).price == utils.round_decimal(insert_field["price"])


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("position_no", range(3))
def test_update_market_depth_delete_entry(position_no):
    security = SecurityFactory.create()

    prices = [utils.round_decimal(Decimal(idx * 100)) for idx in [3, 2, 1]]

    for idx in range(3):
        MarketDataEntryFactory.create(
            security=security,
            entry_type=MarketDataEntry.TYPE_CHOICES.bid,
            position_no=idx,
            price=prices[idx],
            size=Decimal(100.00),
        )

    del_field = {
        "security": security,
        "entry_type": MarketDataEntry.TYPE_CHOICES.bid,
        "position_no": position_no,
    }

    with transaction.atomic():
        tasks._update_market_depth(
            MarketDataEntry.UPDATE_ACTION_CHOICES.delete, del_field
        )

    assert MarketDataEntry.objects.filter(security_id=security.id).count() == 2

    offset = 1 if position_no == 2 else 0

    assert MarketDataEntry.objects.get(
        security_id=security.id, position_no=position_no - offset
    ).price == utils.round_decimal(prices[position_no + 1 - 2 * offset])


@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize("position_no", range(3))
def test_update_market_depth_change_entry(position_no):
    security = SecurityFactory.create()

    for idx in range(3):
        MarketDataEntryFactory.create(
            security=security,
            entry_type=MarketDataEntry.TYPE_CHOICES.bid,
            position_no=idx,
            price=utils.round_decimal(Decimal(100 - idx)),
            size=Decimal(100.00),
        )

    change_field = {
        "security": security,
        "entry_type": MarketDataEntry.TYPE_CHOICES.bid,
        "position_no": position_no,
        "price": utils.round_decimal(Decimal(99.99)),
        "size": utils.round_decimal(Decimal(1.23)),
    }

    with transaction.atomic():
        tasks._update_market_depth(
            MarketDataEntry.UPDATE_ACTION_CHOICES.change, change_field
        )

    assert MarketDataEntry.objects.filter(security_id=security.id).count() == 3
    assert MarketDataEntry.objects.get(
        security_id=security.id, position_no=position_no
    ).price == utils.round_decimal(Decimal(99.99))

    assert MarketDataEntry.objects.get(
        security_id=security.id, position_no=position_no
    ).size == utils.round_decimal(Decimal(1.23))


@pytest.mark.django_db
def test_process_market_data_messages_creates_db_instances(
    sample_w_snapshot_msg, request
):
    request.addfinalizer(wtfix_settings.REDIS_WTFIX.flushall)
    request.addfinalizer(settings.REDIS_TASK_QUEUE.flushall)

    security_id = str(sample_w_snapshot_msg.SecurityID)
    SecurityFactory.create(
        id=security_id
    )  # Create the security instance that this market data will be linked to.

    market_data = MarketDataEntry.objects.filter(security__id=security_id)
    market_data.all().delete()

    wtfix_settings.REDIS_WTFIX.set(
        "dummy_msg_key", encoders.to_json(sample_w_snapshot_msg)
    )  # Simulate message stored in MessageStore

    settings.REDIS_TASK_QUEUE.rpush(
        "dummy_queue_key", "dummy_msg_key"
    )  # Simulate adding the message to the processing queue

    tasks.process_market_data_messages("dummy_queue_key", wtfix_connection.name)

    assert market_data.all().count() == 10
    market_data.all().delete()


@pytest.mark.django_db
@connection_manager(name="order_management")
def test_process_execution_report_messages_updates_market_order_from_new_cleared_execution_reports_even_if_they_have_the_same_timestamp(  # noqa: E501
    sample_8_cleared_msg_seq, request
):
    request.addfinalizer(wtfix_settings.REDIS_WTFIX.flushall)
    request.addfinalizer(settings.REDIS_TASK_QUEUE.flushall)

    # First two cleared execution reports have the same timestamp
    msg_seq = sample_8_cleared_msg_seq[0:2]

    security = SecurityFactory.create(
        id=msg_seq[0].SecurityID.value,
        symbol=msg_seq[0].Symbol.value,
    )

    order = MarketOrderFactory.create(
        id=msg_seq[0].ClOrdID.value,
        account__id=msg_seq[0].Account.value,
        security__id=security.id,
    )
    for msg in msg_seq:
        msg_key = f"dummy_msg_key:{str(msg.MsgSeqNum)}"
        wtfix_settings.REDIS_WTFIX.set(
            msg_key, encoders.to_json(msg)
        )  # Simulate message stored in MessageStore

        settings.REDIS_TASK_QUEUE.rpush(
            "dummy_queue_key", msg_key
        )  # Simulate adding the message to the processing queue

    tasks.process_execution_report_messages("dummy_queue_key", wtfix_connection.name)
    order.refresh_from_db()

    pytest.approx(order.average_price, Decimal(msg_seq[-1].AvgPx.value))

    # Encountering a cleared execution report again should not do anything
    msg_key = f"dummy_msg_key:{str(msg.MsgSeqNum)}"
    settings.REDIS_TASK_QUEUE.rpush(
        "dummy_queue_key", msg_key
    )  # Simulate adding the message to the processing queue

    with mock.patch(
        "sharekiosk_backend.market.tasks._update_market_order"
    ) as _update_market_order_dummy:
        tasks.process_execution_report_messages(
            "dummy_queue_key", wtfix_connection.name
        )
        assert not _update_market_order_dummy.called

        same_order = MarketOrder.objects.get(id=order.id)
        assert order == same_order


@pytest.mark.django_db(transaction=True)
def test_update_market_order_creates_missing_orders(sample_8_status_msg):
    assert not MarketOrder.objects.filter(id=sample_8_status_msg.ClOrdID.value).exists()

    AccountFactory.create(id=sample_8_status_msg.Account.value)
    security = SecurityFactory.create(
        id=sample_8_status_msg.SecurityID.value,
        symbol=sample_8_status_msg.Symbol.value,
    )

    with transaction.atomic():
        tasks._update_market_order(
            sample_8_status_msg,
            sample_8_status_msg.ClOrdID.value,
            security.id,
        )

    assert MarketOrder.objects.filter(id=sample_8_status_msg.ClOrdID.value).exists()


@pytest.mark.django_db
def test_update_market_order_updates_order_from_status_message(sample_8_status_msg):
    security = SecurityFactory.create(
        id=sample_8_status_msg.SecurityID.value,
        symbol=sample_8_status_msg.Symbol.value,
    )

    order = MarketOrderFactory.create(
        id=sample_8_status_msg.ClOrdID.value,
        account__id=sample_8_status_msg.Account.value,
        security__id=security.id,
    )

    with transaction.atomic():
        tasks._update_market_order(
            sample_8_status_msg,
            sample_8_status_msg.ClOrdID.value,
            sample_8_status_msg.SecurityID.value,
        )

    order.refresh_from_db()

    assert _is_equal(
        order,
        sample_8_status_msg,
        skip_tags=[
            # Skip status text and fields that do not occur in execution reports
            wtfix_connection.protocol.Tag.Text,
            wtfix_connection.protocol.Tag.StartDate,
            wtfix_connection.protocol.Tag.EndDate,
            wtfix_connection.protocol.Tag.OrderFlags,
        ],
    )


@pytest.mark.django_db
def test_update_market_order_updates_order_from_cleared_messages(
    sample_8_status_msg, sample_8_cleared_msg_seq
):

    security = SecurityFactory.create(
        id=sample_8_cleared_msg_seq[0].SecurityID.value,
        symbol=sample_8_cleared_msg_seq[0].Symbol.value,
    )

    order = MarketOrderFactory.create(
        id=sample_8_cleared_msg_seq[0].ClOrdID.value,
        account__id=sample_8_cleared_msg_seq[0].Account.value,
        security__id=security.id,
    )

    for msg in sample_8_cleared_msg_seq:
        with transaction.atomic():
            tasks._update_market_order(
                msg,
                msg.ClOrdID.value,
                msg.SecurityID.value,
            )

    # Order should be equal to the last cleared message received
    order.refresh_from_db()
    assert _is_equal(
        order,
        msg,
        skip_tags=[
            # Skip fields that do not appear in cleared execution reports
            wtfix_connection.protocol.Tag.OrdType,
            wtfix_connection.protocol.Tag.TimeInForce,
            wtfix_connection.protocol.Tag.OrderQty,
            wtfix_connection.protocol.Tag.ExpireDate,
            wtfix_connection.protocol.Tag.SecurityType,
            wtfix_connection.protocol.Tag.OrderFlags,
        ],
    )


@pytest.mark.django_db(transaction=True)
def test_update_execution_report_creates_and_updates_execution_reports(
    execution_report_status_msg,
):
    security_id = str(execution_report_status_msg.SecurityID)
    account_id = str(execution_report_status_msg.Account)

    # Create the MarketOrder that this update is for
    market_order = MarketOrderFactory.create(
        account__id=account_id,
        security__id=security_id,
    )

    execution_report_status_msg.ExecType = "c"
    execution_report_status_msg.ClOrdID = market_order.id
    execution_report_status_msg.OrigClOrdID = market_order.id

    assert not ExecutionReport.objects.filter(client_order_id=market_order.id).exists()

    tasks._update_execution_report(
        execution_report_status_msg, market_order.id, security_id
    )

    report = ExecutionReport.objects.get(client_order_id=market_order.id)

    execution_report_status_msg.AvgPx += 1.23
    tasks._update_execution_report(
        execution_report_status_msg, market_order.id, security_id
    )

    report.refresh_from_db()
    assert _is_equal(
        report,
        execution_report_status_msg,
        skip_tags=[
            # Skip status text and fields that do not occur in execution reports
            wtfix_connection.protocol.Tag.Text,
            wtfix_connection.protocol.Tag.StartDate,
            wtfix_connection.protocol.Tag.EndDate,
            wtfix_connection.protocol.Tag.OrderFlags,
        ],
    )


@pytest.mark.django_db
def test_update_execution_report_raises_exception_if_not_called_with_a_cleared_report(
    execution_report_status_msg,
):

    security_id = str(execution_report_status_msg.SecurityID)
    security = SecurityFactory.create(
        id=security_id
    )  # Create the security instance that this status update refers to.

    # Create the MarketOrder that this update is for
    market_order = MarketOrderFactory.create(security=security)

    with pytest.raises(
        ValidationError,
        match="Only Execution Reports of type 'c' can be used to update database entries!",
    ):
        tasks._update_execution_report(
            execution_report_status_msg, market_order.id, security_id
        )


# @pytest.mark.django_db
# def test_submit_new_single_order():
#     order = MarketOrderFactory.create(status=MarketOrder.STATUS_CHOICES.pending)
#     broker_rep_id = RepresentativeIDFactory.build()
#
#     with mock.patch("requests.post") as mock_post:
#         mock_response = mock.MagicMock(Response)
# noqa         mock_response.content = mock.PropertyMock(return_value=json.dumps(JsonResultResponse(True, "", {})).encode())()
#
#         mock_post.return_value = mock_response
#
#         tasks.submit_new_single_order(order.id, broker_rep_id)


def _is_equal(obj, fix_msg, skip_tags=None):
    # Helper function to check if an object has been updated from the given FIX Execution Report message

    if skip_tags is None:
        skip_tags = []

    fix_data = obj.generate_fix_message(
        wtfix_connection.protocol.MsgType.ExecutionReport
    ).data

    for tag, value in fix_data.items():
        if tag in [
            wtfix_connection.protocol.Tag.AvgPx,
            wtfix_connection.protocol.Tag.CumQty,
            wtfix_connection.protocol.Tag.LastPx,
            wtfix_connection.protocol.Tag.LastQty,
            wtfix_connection.protocol.Tag.Price,
            wtfix_connection.protocol.Tag.LeavesQty,
        ]:
            # Decimal values
            pytest.approx(Decimal(fix_msg[tag].value), Decimal(str(value)))
        elif tag == wtfix_connection.protocol.Tag.TransactTime:
            # Revert to checking against date in order
            msg_time = datetime.datetime.strptime(
                fix_msg.TransactTime.value, "%Y%m%d-%H:%M:%S.%f"
            )
            msg_time = timezone.make_aware(msg_time, utc)
            assert obj.transact_time == msg_time
        elif tag in skip_tags:
            continue
        else:
            try:
                assert str(fix_msg[tag].value) == str(value)
            except AssertionError:
                pytest.fail(
                    f"Tag {tag} is not equal.\nExpected: '{str(value)}'\nActual: '{str(fix_msg[tag].value)}'"
                )

    return True
