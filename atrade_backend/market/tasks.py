import json
import logging
import textwrap

import dramatiq
import requests
from django import db
from django.core.exceptions import ValidationError
from django.db import transaction
from dramatiq.results import ResultError
from django.utils import timezone
from wtfix.core import decoders, encoders
from wtfix.core.exceptions import TagNotFound
from wtfix.protocol.common import Tag, MsgType
from wtfix.conf import settings as wtfix_settings

from atrade_backend.brokers.models import Broker
from atrade_backend.clients.models import MarketOrder, Client
from atrade_backend.core import utils
from atrade_backend.core.wtfix import utils as fix_utils
from atrade_backend.core.models import ConnectionStatus
from atrade_backend.market.models import (
    Security,
    MarketData,
    SecurityTradingStatus,
    MarketDataEntry)
from atrade_backend.market.models_ import ExecutionReport

logger = logging.getLogger(__name__)


FIX_MSG_SAVE_TIMEOUT = 300_000  # 5 minutes


# Don't retry - next scheduled check should only be 60 seconds away
@dramatiq.actor(max_retries=0, time_limit=30000)
def check_mds_connection():
    """
    Check the status of the connection to the 4AX market data server.

    Will update the relevant ConnectionStatus database entry.

    :return: The newly created or updated ConnectionStatus object for the registry system.
    """

    return ConnectionStatus.update_or_create(
        wtfix_settings.MARKET_DATA_SETTINGS["HOST"],
        int(wtfix_settings.MARKET_DATA_SETTINGS["PORT"])
    )


# Don't retry - next scheduled check should only be 60 seconds away
@dramatiq.actor(max_retries=0, time_limit=30000)
def check_oms_connection():
    """
    Check the status of the connection to the 4AX order management server.

    Will update the relevant ConnectionStatus database entry.

    :return: The newly created or updated ConnectionStatus object for the registry system.
    """

    return ConnectionStatus.update_or_create(
        wtfix_settings.ORDER_MANAGEMENT_SETTINGS["HOST"],
        int(wtfix_settings.ORDER_MANAGEMENT_SETTINGS["PORT"])
    )


@dramatiq.actor(time_limit=FIX_MSG_SAVE_TIMEOUT)
def save_security_definition(message):
    """
    Saves a security information from a Security Definition message to the database.

    :param message: A Security Definition FIX message (MsgType "d").
    """
    message = decoders.from_json(message)
    fields = Security.get_field_defaults_from_fieldmap(message)
    try:
        Security.objects.update_or_create(id=str(message.SecurityID), defaults=fields)
    except ValidationError as e:
        logger.error(
            f"Error trying to save security definition using fields {fields}: {e}."
        )


@dramatiq.actor(time_limit=FIX_MSG_SAVE_TIMEOUT)
def save_security_trading_status(message):
    message = decoders.from_json(message)
    fields = SecurityTradingStatus.get_field_defaults_from_fieldmap(message)
    try:
        SecurityTradingStatus.objects.update_or_create(
            security__id=str(message.SecurityID), defaults=fields
        )
    except ValidationError as e:
        logger.error(
            f"Error trying to save security trading status using fields {fields}: {e}."
        )


@dramatiq.actor(time_limit=FIX_MSG_SAVE_TIMEOUT)
def save_market_data_history(message):
    """
    Saves historical market data for a Market Data Snapshot Full Refresh message to the database.

    :param message: A Market Data Snapshot Full Refresh FIX message (MsgType "W").
    """
    message = decoders.from_json(message)
    security = Security.objects.get(id=str(message.SecurityID))
    for fields in MarketData.get_field_defaults_from_fieldmap(message):
        try:
            MarketData.objects.update_or_create(
                security=security, date=fields["date"], defaults=fields
            )
        except db.IntegrityError as e:
            price_fields = ["opening_price", "high_price", "low_price", "closing_price"]

            if any(fields[price] is not None for price in price_fields):
                # We don't save 'None' trading days so that we can fill the history gaps later on
                # Only care about errors due to pricing information only being partially complete
                logger.error(
                    f"Could not save save market data history using fields {fields}: {e}."
                )


@dramatiq.actor(time_limit=FIX_MSG_SAVE_TIMEOUT)
def save_market_data_snapshot(message):
    """
    Saves market data entries for a Market Data Snapshot Full Refresh message to the database.

    :param message: A Market Data Snapshot Full Refresh FIX message (MsgType "W").
    """
    message = decoders.from_json(message)
    security = Security.objects.get(id=str(message.SecurityID))
    md_entries = message[Tag.NoMDEntries]

    for idx, fields in enumerate(
        MarketDataEntry.get_field_defaults_from_fieldmap(message)
    ):

        md_update_action = MarketDataEntry.get_action_for_group(md_entries[idx])

        if md_update_action == 2:  # Delete
            MarketDataEntry.objects.filter(
                security=security,
                entry_type=fields["entry_type"],
                position_no=fields["position_no"],
            ).delete()
        else:
            MarketDataEntry.objects.update_or_create(
                security=security,
                entry_type=fields["entry_type"],
                position_no=fields["position_no"],
                defaults=fields,
            )


@dramatiq.actor(retry_when=utils.is_market_open, time_limit=FIX_MSG_SAVE_TIMEOUT)
def submit_new_single_order(order_id, broker_rep_registry_id):
    """
    Submit a new market order to the exchange.

    :param order_id: The 'id' of the MarketOrder instance to submit to the exchange.
    :param broker_rep_registry_id: The broker representative that is submitting this message to the exchange.
    :return:
    """

    Broker.objects.get(rep_ids__registry_id__in=[broker_rep_registry_id]).activate()

    with transaction.atomic():
        instruction = (
            MarketOrder.objects.select_related("client", "security")
            .select_for_update(of=("self",))
            .get(id=order_id)
        )

        if (
            instruction.status not in[MarketOrder.STATUS_CHOICES.pending, MarketOrder.STATUS_CHOICES.failed]
        ):
            # IDEMPOTENCY TEST: Only process pending orders that have not been submitted to the market yet, or
            # orders that failed to submit on previous attempts.
            return

        order_msg = instruction.generate_fix_message(MsgType.NewOrderSingle)
        del order_msg.OrdStatus  # Never submit status to the market

        response = requests.post(
            "http://localhost:5000/send", data={"message": encoders.to_json(order_msg)}
        )
        result = json.loads(response.content)

        if result["success"] is True:
            # Success
            instruction.status = MarketOrder.STATUS_CHOICES.submitted
            instruction.status_text = f"Submitted at {timezone.localtime()}."

            # Save only specific fields so that we do not change 'modified' timestamp again.
            instruction.save(update_fields=["status", "status_text"])

            logger.info(f"Processed market order '{instruction}'.")

            return  # Success: return to avoid catch-all exception below

        else:
            # Failed
            instruction.status = MarketOrder.STATUS_CHOICES.failed
            instruction.status_text = textwrap.shorten(
                f"Submission failed: {result['message']} ({timezone.localtime()}).",
                width=64
            )
            # Save only specific fields so that we do not change 'modified' timestamp again.
            instruction.save(update_fields=["status", "status_text"])

    # We need the 'atomic' block to complete successfully so that status changes can be committed.
    # But we still want the dramatiq task to fail so that it can be re-tried. So raise exception.
    raise ResultError(
        f"Submission of market order '{instruction}' failed: "
        f"{result['message']}."
    )


# Retry forever, timeout after 5 minutes
@dramatiq.actor(retry_when=utils.is_market_open, time_limit=FIX_MSG_SAVE_TIMEOUT)
def submit_order_cancel_request(order_id, broker_rep_registry_id):
    """
    Submit an order cancellation request to the exchange.

    :param order_id: The 'id' of the MarketOrder instance to submit the cancellation for.
    :param broker_rep_registry_id: The broker representative that is submitting this message to the exchange.
    :return:
    """

    Broker.objects.get(rep_ids__registry_id__in=[broker_rep_registry_id]).activate()

    with transaction.atomic():
        instruction = (
            MarketOrder.objects.select_related("client", "security")
            .select_for_update(of=("self",))
            .get(id=order_id)
        )

        if (
            instruction.status not in [MarketOrder.STATUS_CHOICES.request_cancel, MarketOrder.STATUS_CHOICES.failed,]
        ):
            # IDEMPOTENCY TEST: Only process orders for which the cancellation has not be acknowledged yet, or
            # cancellation requests that failed to submit on previous attempts.
            return

        instruction.transact_time = None  # Ensure we generate a new transaction time
        order_msg = instruction.generate_fix_message(MsgType.OrderCancelRequest)

        order_msg.OrigClOrdID = instruction.id  # Set original client ID

        for tag in list(order_msg.keys()).copy():
            # Strip instruction of all fields that are not relevant for cancellations
            if tag not in [35, 1, 11, 37, 41, 48, 54, 55, 58, 60, 76, 100, 167, 1028]:
                del order_msg[tag]

        response = requests.post(
            "http://localhost:5000/send", data={"message": encoders.to_json(order_msg)}
        )
        result = json.loads(response.content)

        if result["success"] is True:
            # Success
            instruction.status = MarketOrder.STATUS_CHOICES.request_cancel
            instruction.status_text = f"Cancellation requested at {timezone.localtime()}."

            # Save only specific fields so that we do not change 'modified' timestamp again.
            instruction.save(update_fields=["status", "status_text"])

            logger.info(f"Processed cancellation instruction '{instruction}'.")

            return  # Success, return to avoid catch-all exception below

        else:
            # Failed
            instruction.status = MarketOrder.STATUS_CHOICES.failed
            instruction.status_text = textwrap.shorten(
                f"Cancellation failed: {result['message']} ({timezone.localtime()}).",
                width=64
            )
            # Save only specific fields so that we do not change 'modified' timestamp again.
            instruction.save(update_fields=["status", "status_text"])

    # We need the 'atomic' block to complete successfully so that status changes can be committed.
    # But we still want the dramatiq task to fail so that it can be re-tried. So raise exception.
    raise ResultError(
        f"Cancellation request for market order '{instruction}' failed: "
        f"{result['message']}."
    )


@dramatiq.actor(time_limit=FIX_MSG_SAVE_TIMEOUT)
def process_order_update(message):
    """
    Update / create an ExecutionReport (and related historical MarketOrders) for this message.

    :param message: An Execution Report FIX message (MsgType "8").
    """
    message = decoders.from_json(message)
    try:
        client = Client.objects.get(account_id=str(message.Account))
    except Client.DoesNotExist:
        # Client does not exist - should only happen during migration
        logger.error(
            f"Client with broker ID {str(message.Account)} does not exist in broker system. "
            f"Could not save order for message {message}."
        )
        return

    security = Security.objects.get(id=str(message.SecurityID))

    order = update_market_order(message, client, security)
    update_execution_report(message, order)


def update_market_order(message, client, security):
    with transaction.atomic():
        try:
            order = MarketOrder.objects.get(id=message.ClOrdID)
            transact_time = fix_utils.datetime_from_fix_value(str(message.TransactTime))

            if transact_time > order.transact_time:
                # This is a more recent execution report message: update order info
                order.transact_time = transact_time
                try:
                    order.status = str(message.OrdStatus)
                except TagNotFound:
                    # Ignore
                    pass
                try:
                    order.status_text = str(message.Text)
                except TagNotFound:
                    # Ignore
                    pass

                order.save()
                return order

        except MarketOrder.DoesNotExist:
            return create_historical_market_order(message, client, security)


def create_historical_market_order(message, client, security):
    defaults = {
        **{"client_id": client.id, "security_id": security.id},
        **{
            field: value
            for field, value in MarketOrder.get_field_defaults_from_fieldmap(
                message
            ).items()
            if value is not None
        },
    }

    order, _ = MarketOrder.objects.create(id=defaults.pop("id"), defaults=defaults)
    return order


def update_execution_report(message, order):
    defaults = {
        **{"client_order_id": order.id, "client_id": order.client.id, "security_id": order.security.id},
        **{
            field: value
            for field, value in ExecutionReport.get_field_defaults_from_fieldmap(
                message
            ).items()
            if value is not None
        },
    }

    # defaults["quantity"] = Decimal(defaults["quantity_filled"]) + Decimal(
    #     defaults["quantity_remaining"]
    # )

    order, _ = ExecutionReport.objects.update_or_create(
        client_order_id=defaults.pop("client_order_id"),
        order_id=defaults.pop("order_id"),
        execution_id=defaults.pop("execution_id"),
        defaults=defaults
    )
    return order
