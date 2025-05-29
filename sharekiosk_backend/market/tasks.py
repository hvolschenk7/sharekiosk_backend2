import copy
import csv
import json
import logging
import re
import textwrap
from datetime import datetime
from decimal import Decimal

import dramatiq
from allauth.account.adapter import get_adapter
from django import db
from django.conf import settings
from django.contrib.humanize.templatetags.humanize import intcomma
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from dramatiq import RateLimitExceeded
from dramatiq import rate_limits
from dramatiq.rate_limits import backends
from dramatiq.results import ResultError
from wtfix.conf import settings as wtfix_settings

from wtfix.core import decoders, encoders
from wtfix.core.exceptions import TagNotFound
from wtfix.protocol.contextlib import connection, connection_manager

from sharekiosk_backend.auth.utils import get_exchange_news_recipients, get_system_user
from sharekiosk_backend.brokers.models import Broker
from sharekiosk_backend.clickatell import tasks
from sharekiosk_backend.clients.models import MarketOrder, JuristicPersonModel
from sharekiosk_backend.core import utils
from sharekiosk_backend.core.wtfix import utils as fix_utils
from sharekiosk_backend.core.models import ConnectionStatus
from sharekiosk_backend.market.models import (
    Security,
    MarketData,
    SecurityTradingStatus,
    MarketDataEntry,
)
from sharekiosk_backend.market.models_import_conflicts import ExecutionReport, Fee
from sharekiosk_backend.market.wtfix.apps.data import MarketDataRedisPubSubApp
from sharekiosk_backend.market.wtfix.apps.orders import OrderManagementRedisPubSubApp
from sharekiosk_backend.market.wtfix.message.data import (
    historical_market_data_request_message_factory,
    market_data_request_message_factory,
)
from sharekiosk_backend.market.wtfix.protocol import argo
from sharekiosk_backend.registry.models import Account

logger = logging.getLogger(__name__)

FIX_MSG_SAVE_TIMEOUT = 60_000  # 60 seconds

backend = backends.redis.RedisBackend(client=settings.REDIS_TASK_QUEUE)
DISTRIBUTED_MUTEXES = {}


def _get_mutex(redis_queue_key):
    """
    Convenience function for obtaining distributed mutual exclusion locks for processing various Redis lists.

    See: https://dramatiq.io/cookbook.html?highlight=distributed_mutex#rate-limiting-work

    :param redis_queue_key: the name of the Redis list to obtain the lock on.
    :return: The ConcurrentRateLimiter for the relevant Redis list.
    """
    return DISTRIBUTED_MUTEXES.setdefault(
        redis_queue_key,
        rate_limits.ConcurrentRateLimiter(backend, f"{redis_queue_key}:mutex", limit=1),
    )


# Don't retry - next scheduled check should only be 60 seconds away
@dramatiq.actor(max_retries=0, time_limit=30_000)
def check_mds_connection():
    """
    Check the status of the connection to the 4AX market data server.

    Will update the relevant ConnectionStatus database entry.

    :return: The newly created or updated ConnectionStatus object for the registry system.
    """

    return ConnectionStatus.update_or_create(
        wtfix_settings.MARKET_DATA_SETTINGS["HOST"],
        int(wtfix_settings.MARKET_DATA_SETTINGS["PORT"]),
    )


# Don't retry - next scheduled check should only be 60 seconds away
@dramatiq.actor(max_retries=0, time_limit=30_000)
def check_oms_connection():
    """
    Check the status of the connection to the 4AX order management server.

    Will update the relevant ConnectionStatus database entry.

    :return: The newly created or updated ConnectionStatus object for the registry system.
    """

    return ConnectionStatus.update_or_create(
        wtfix_settings.ORDER_MANAGEMENT_SETTINGS["HOST"],
        int(wtfix_settings.ORDER_MANAGEMENT_SETTINGS["PORT"]),
    )


# TODO: Update to use bulk update once django 2.2 is released.
# See https://docs.djangoproject.com/en/2.2/topics/db/queries/#updating-multiple-objects-at-once
# Retry every 10 minutes for entire 7-hour trading day
@dramatiq.actor(max_retries=47, max_backoff=600_000, time_limit=FIX_MSG_SAVE_TIMEOUT)
def process_security_definition_messages(redis_queue_key, connection_name):
    """
    Saves security information from a Security Definition messages to the database.

    :param redis_queue_key: The key of the Redis queue that contains the list of Security Definition FIX message
    (MsgType "d") keys in the MessageStore.
    :param connection_name: The name of the FIX connection that this task instruction originated from.

    """
    with connection_manager(connection_name):
        try:
            with _get_mutex(
                redis_queue_key
            ).acquire():  # Only permit one actor at a time to process the queue

                message_key = settings.REDIS_TASK_QUEUE.lpop(redis_queue_key)
                while message_key is not None:

                    message = decoders.from_json(
                        wtfix_settings.REDIS_WTFIX.get(message_key)
                    )
                    security_id = str(message.SecurityID)
                    fields = Security.get_field_defaults_from_fieldmap(message)

                    with transaction.atomic():
                        obj, created = Security.objects.update_or_create(
                            id=security_id, defaults=fields
                        )

                        history_model = obj.history.model
                        latest_history = history_model.objects.filter(id=obj.id).latest('history_date')
                        latest_history.history_user = get_system_user()

                        if created:
                            latest_history.history_change_reason = f"Security created from task process_security_definition_messages"
                        else:
                            latest_history.history_change_reason = f"Security updated from task process_security_definition_messages"

                        latest_history.save()

                        # Also get the historical and current market data for this security.
                        if (
                            _submit_historical_market_data_request(security_id) == 0
                            or _submit_market_data_request(security_id) == 0
                        ):
                            raise ResultError(
                                f"Submission of historical and current market data request for '{security_id}' failed: "
                                f"No subscribers available."
                            )

                    message_key = settings.REDIS_TASK_QUEUE.lpop(redis_queue_key)

        except RateLimitExceeded as e:
            # Another worker is already processing the queue.
            if settings.REDIS_TASK_QUEUE.llen(redis_queue_key) > 0:
                # There are more elements in the queue to be processed - re-queue worker.
                raise e
            # Implicit: queue has already been processed in its entirety - nothing more to do.

        except Exception as e:
            # Put the message back on the queue if errors of any kind occur.
            settings.REDIS_TASK_QUEUE.rpush(redis_queue_key, message_key)
            logger.error(
                f"Error trying to process security definition message: {e}.",
                extra={"message_content": message},
            )
            raise e


def _submit_historical_market_data_request(
    security_id, from_date: datetime = None, to_date: datetime = None
):
    request_msg = historical_market_data_request_message_factory(
        security_id, from_date=from_date, to_date=to_date
    )

    return wtfix_settings.REDIS_WTFIX.publish(
        MarketDataRedisPubSubApp.SEND_CHANNEL, encoders.to_json(request_msg)
    )


def _submit_market_data_request(security_id):
    request_msg = market_data_request_message_factory(security_id)

    return wtfix_settings.REDIS_WTFIX.publish(
        MarketDataRedisPubSubApp.SEND_CHANNEL, encoders.to_json(request_msg)
    )


# TODO: Update to use bulk update once django 2.2 is released.
# See https://docs.djangoproject.com/en/2.2/topics/db/queries/#updating-multiple-objects-at-once
# Retry every 10 minutes for entire 7-hour trading day
@dramatiq.actor(max_retries=47, max_backoff=600_000, time_limit=FIX_MSG_SAVE_TIMEOUT)
def process_historical_market_data_messages(redis_queue_key, connection_name):
    """
    Saves historical market data for a Market Data Snapshot Full Refresh message to the database.

    :param redis_queue_key: The key for the Redis queue that contains the keys of the historical Market Data Snapshot
    Full Refresh FIX messages (MsgType "W") in the MessageStore.
    :param connection_name: The name of the FIX connection that this task instruction originated from.
    """
    with connection_manager(connection_name):
        try:
            with _get_mutex(
                redis_queue_key
            ).acquire():  # Only permit one actor at a time to process the queue

                message_key = settings.REDIS_TASK_QUEUE.lpop(redis_queue_key)
                while message_key is not None:
                    message = decoders.from_json(
                        wtfix_settings.REDIS_WTFIX.get(message_key)
                    )

                    with transaction.atomic():
                        for fields in MarketData.get_field_defaults_from_fieldmap(
                            message
                        ):
                            try:
                                fields['opening_price'] = fields.get('opening_price', Decimal(0.0000))
                                fields['high_price'] = fields.get('high_price', Decimal(0.0000))
                                fields['low_price'] = fields.get('low_price', Decimal(0.0000))
                                fields['closing_price'] = fields.get('closing_price', Decimal(0.0000))
                                fields['total_volume'] = fields.get('total_volume', Decimal(0.0000))
                                fields['total_value'] = fields.get('total_value', Decimal(0.0000))

                                obj, created = MarketData.objects.update_or_create(
                                    security_id=str(message.SecurityID),
                                    date=fields["date"],
                                    defaults=fields,
                                )

                                history_model = obj.history.model
                                latest_history = history_model.objects.filter(id=obj.id).latest('history_date')
                                latest_history.history_user = get_system_user()

                                if created:
                                    latest_history.history_change_reason = f"MarketData created from task process_historical_market_data_messages"
                                else:
                                    latest_history.history_change_reason = f"MarketData updated from task process_historical_market_data_messages"

                                latest_history.save()
                            except db.IntegrityError as e:
                                price_fields = [
                                    "opening_price",
                                    "high_price",
                                    "low_price",
                                    "closing_price",
                                ]

                                if not any(
                                    fields[price] is None for price in price_fields
                                ):
                                    # We don't save 'None' trading days so that we can fill the history gaps later on
                                    # Only care about errors due to pricing information only being partially complete
                                    logger.error(
                                        f"Could not save save market data history: {e}.",
                                        extra={"fields": fields},
                                    )

                    message_key = settings.REDIS_TASK_QUEUE.lpop(redis_queue_key)

        except RateLimitExceeded as e:
            # Another worker is already processing the queue.
            if settings.REDIS_TASK_QUEUE.llen(redis_queue_key) > 0:
                # There are more elements in the queue to be processed - re-queue worker.
                raise e
            # Implicit: queue has already been processed in its entirety - nothing more to do.

        except Exception as e:
            # Put the message back on the queue if errors of any kind occur.
            settings.REDIS_TASK_QUEUE.rpush(redis_queue_key, message_key)
            logger.error(
                f"Error trying to save historical market data message: {e}.",
                extra={"message_content": message},
            )
            raise e


# Retry every 10 minutes for entire 7-hour trading day
@dramatiq.actor(max_retries=47, max_backoff=600_000, time_limit=FIX_MSG_SAVE_TIMEOUT)
def process_market_data_messages(redis_queue_key, connection_name):
    """
    Saves market data entries for Market Data Snapshot Full Refresh messages to the database.

    :param redis_queue_key: The name of the Redis list containing the message keys to be processed. The keys
    should already be available in the Message Store and can be for either Market Data Snapshot Full ("W") or
    Incremental ("X") refresh FIX messages
    :param connection_name: The name of the FIX connection that this task instruction originated from.
    """
    with connection_manager(connection_name):
        try:
            with _get_mutex(
                redis_queue_key
            ).acquire():  # Only permit one actor at a time to process the queue

                message_key = settings.REDIS_TASK_QUEUE.lpop(redis_queue_key)
                while message_key is not None:
                    message = decoders.from_json(
                        wtfix_settings.REDIS_WTFIX.get(message_key)
                    )
                    _update_market_data_entries(message)

                    message_key = settings.REDIS_TASK_QUEUE.lpop(redis_queue_key)

        except RateLimitExceeded as e:
            # Another worker is already processing the queue.
            if settings.REDIS_TASK_QUEUE.llen(redis_queue_key) > 0:
                # There are more elements in the queue to be processed - re-queue worker.
                raise e
            # Implicit: queue has already been processed in its entirety - nothing more to do.

        except Exception as e:
            # Put the message back on the queue if errors of any kind occur.
            settings.REDIS_TASK_QUEUE.rpush(redis_queue_key, message_key)
            logger.error(
                f"Error trying to process market data message: {e}.",
                extra={"message_content": message},
            )
            raise e


def _update_market_data_entries(message):
    security_id = str(message.SecurityID)
    md_entries = message[connection.protocol.Tag.NoMDEntries]

    is_full_refresh = message.type == str(
        connection.protocol.MsgType.MarketDataSnapshotFullRefresh
    )
    depth_cleared = False

    with transaction.atomic():
        for idx, fields in enumerate(
            MarketDataEntry.get_field_defaults_from_fieldmap(message)
        ):

            entry_type = fields["entry_type"]
            md_update_action = MarketDataEntry.get_action_for_group(md_entries[idx])

            if entry_type in [
                MarketDataEntry.TYPE_CHOICES.bid,
                MarketDataEntry.TYPE_CHOICES.offer,
            ]:
                if is_full_refresh and not depth_cleared:
                    # Clear the market depth when we receive bids or offers as part of a full refresh.
                    # The depth should be re-built from scratch as part of this MarketDataSnapshotFullRefresh message
                    MarketDataEntry.objects.filter(
                        security_id=security_id,
                        entry_type__in=[
                            MarketDataEntry.TYPE_CHOICES.bid,
                            MarketDataEntry.TYPE_CHOICES.offer,
                        ],
                    ).delete()

                    depth_cleared = True

                _update_market_depth(md_update_action, fields)

            else:
                _update_market_data_entry(md_update_action, fields)


def _update_market_depth(md_update_action, fields):
    security_id = fields["security"].id

    current_depth = (
        MarketDataEntry.objects.select_for_update(of=("self",))
        .filter(security_id=security_id, entry_type=fields["entry_type"])
        .order_by("position_no")
    )

    new_depth = list(current_depth)
    position_no = int(fields["position_no"])

    if md_update_action == MarketDataEntry.UPDATE_ACTION_CHOICES.delete:
        # Delete entry and re-set position numbers
        new_depth[position_no].delete()
        del new_depth[position_no]

        for idx, md_entry in enumerate(new_depth):
            # Move entries 'up' in the list. The unique constraint on position_no works because an entry either:
            #   1. keeps its position_no in the list' or
            #   2. moves up one position, filling the position_no of the entry that was just deleted or moved above it.
            md_entry.position_no = idx
            obj = md_entry.save()
            if obj:
                history_model = obj.history.model
                latest_history = history_model.objects.filter(id=obj.id).latest('history_date')

                latest_history.history_user = get_system_user()
                latest_history.history_change_reason = f"MarketDataEntry updated from task _update_market_depth"
                latest_history.save()

    elif md_update_action == MarketDataEntry.UPDATE_ACTION_CHOICES.new:
        # Make space for new entry. We reverse the order of the bottom portion of the list so that each entry is
        # moved 'down' while still enforcing the unique constraint on position_no.
        bottom_depth = reversed(new_depth[position_no:])

        for bottom_entry in bottom_depth:
            bottom_entry.position_no += 1
            obj = bottom_entry.save()
            if obj:
                history_model = obj.history.model
                latest_history = history_model.objects.filter(id=obj.id).latest('history_date')

                latest_history.history_user = get_system_user()
                latest_history.history_change_reason = f"MarketDataEntry updated from task _update_market_depth"
                latest_history.save()

        # Save new entry in the space (position_no) that's been created for it by moving the other entries down.
        md_entry = MarketDataEntry(security_id=security_id, **fields)
        obj = md_entry.save()
        if obj:
            history_model = obj.history.model
            latest_history = history_model.objects.filter(id=obj.id).latest('history_date')

            latest_history.history_user = get_system_user()
            latest_history.history_change_reason = f"MarketDataEntry updated from task _update_market_depth"
            latest_history.save()

    elif md_update_action == MarketDataEntry.UPDATE_ACTION_CHOICES.change:
        # Update existing entry
        md_entry = new_depth[position_no]
        fields.pop("security")  # Security may never change
        for field, value in fields.items():
            setattr(md_entry, field, value)

        obj = md_entry.save()
        if obj:
            history_model = obj.history.model
            latest_history = history_model.objects.filter(id=obj.id).latest('history_date')

            latest_history.history_user = get_system_user()
            latest_history.history_change_reason = f"MarketDataEntry updated from task _update_market_depth"
            latest_history.save()

    else:
        raise ValidationError(f"Unknown MDUpdateAction '{md_update_action}'.")


def _update_market_data_entry(md_update_action, fields):
    security_id = fields["security"].id
    entry_type = fields["entry_type"]

    if md_update_action == MarketDataEntry.UPDATE_ACTION_CHOICES.delete:
        MarketDataEntry.objects.filter(
            security_id=security_id, entry_type=entry_type
        ).delete()
    else:
        # Always provide a default position_no so that we can enforce 'unique-together' constraints.
        position_no = fields.pop("position_no", 0)
        if position_no is None:
            position_no = 0

        obj, created = MarketDataEntry.objects.update_or_create(
            security_id=security_id,
            entry_type=entry_type,
            position_no=position_no,
            defaults=fields,
        )

        history_model = obj.history.model
        latest_history = history_model.objects.filter(id=obj.id).latest('history_date')
        latest_history.history_user = get_system_user()

        if created:
            latest_history.history_change_reason = f"MarketDataEntry created from task _update_market_data_entry"
        else:
            latest_history.history_change_reason = f"MarketDataEntry updated from task _update_market_data_entry"

        latest_history.save()


# Retry every 10 minutes for entire 7-hour trading day
@dramatiq.actor(max_retries=47, max_backoff=600_000, time_limit=FIX_MSG_SAVE_TIMEOUT)
def process_security_trading_status_messages(redis_queue_key, connection_name):
    with connection_manager(connection_name):
        try:
            with _get_mutex(
                redis_queue_key
            ).acquire():  # Only permit one actor at a time to process the queue

                message_key = settings.REDIS_TASK_QUEUE.lpop(redis_queue_key)

                while message_key is not None:
                    message = decoders.from_json(
                        wtfix_settings.REDIS_WTFIX.get(message_key)
                    )
                    security_id = str(message.SecurityID)
                    fields = SecurityTradingStatus.get_field_defaults_from_fieldmap(
                        message
                    )

                    # TODO: Remove this hard-coded trading status setting for de-listed securities
                    # See https://github.com/a-trade-brokerage/sharekiosk_backend/issues/299 for details
                    if security_id == "1000000149":  # 4ANWK
                        fields[
                            "status"
                        ] = SecurityTradingStatus.TRADING_STATUS.de_listed

                    obj, created = SecurityTradingStatus.objects.update_or_create(
                        security__id=security_id, defaults=fields
                    )

                    history_model = obj.history.model
                    latest_history = history_model.objects.filter(security=obj.security).latest('history_date')
                    latest_history.history_user = get_system_user()

                    if created:
                        latest_history.history_change_reason = f"SecurityTradingStatus created from task process_security_trading_status_messages"
                    else:
                        latest_history.history_change_reason = f"SecurityTradingStatus updated from task process_security_trading_status_messages"

                    latest_history.save()

                    message_key = settings.REDIS_TASK_QUEUE.lpop(redis_queue_key)

        except RateLimitExceeded:
            # Another process is already processing the queue.
            # We receive security trading status updates so frequently that we can just wait until the next
            # FIX message is received, which will trigger processing the entire queue anyway.
            pass

        except Exception as e:
            # Put the message back on the queue if errors of any kind occur.
            settings.REDIS_TASK_QUEUE.rpush(redis_queue_key, message_key)
            logger.error(
                f"Error trying to process security trading status message: {e}.",
                extra={"message_content": message},
            )
            raise e


# Try up to 16 times up to 5 minutes apart for a total of 62.75 minutes. Timeout if not successful in 30 seconds
@dramatiq.actor(max_retries=16, max_backoff=300_000, time_limit=30_000)
def distribute_exchange_news_notification_emails(message_key, connection_name):
    with connection_manager(connection_name):
        message = decoders.from_json(wtfix_settings.REDIS_WTFIX.get(message_key))

        brokers = Broker.objects.all()

        for broker in brokers:
            with broker:
                # Email notifying team members that a news item has been published on the exchange
                url_link = str(
                    message.get(connection.protocol.Tag.URLLink, "(no link provided)")
                )
                if len(url_link) == 0:
                    url_link = "(no link provided)"

                ctx = {
                    "broker": broker,
                    "sending_time": str(
                        message.get(
                            connection.protocol.Tag.OrigTime, "(no timestamp available"
                        )
                    ),
                    "symbol": str(
                        message.get(
                            connection.protocol.Tag.Symbol, "(no symbol provided)"
                        )
                    ),
                    "headline": str(
                        message.get(
                            connection.protocol.Tag.Headline, "(no headline provided)"
                        )
                    ),
                    "news_headline": str(message.get(10081, "(no headline provided)")),
                    "text": str(message.get(connection.protocol.Tag.Text, "(no text)")),
                    "url_link": url_link,
                }

                email_template = "market/email/exchange_news_team_notification"

                users = get_exchange_news_recipients()
                for user in users:
                    user_name = user.get_short_name()
                    if user_name == JuristicPersonModel.DEFAULT_NAME:
                        user_name = "team member"

                    ctx["user_name"] = user_name

                    get_adapter().send_mail(email_template, user.email, ctx)


@dramatiq.actor(
    retry_when=utils.is_market_open,
    max_backoff=600_000,
    time_limit=FIX_MSG_SAVE_TIMEOUT,
)
def submit_new_single_order(order_id, broker_rep_registry_id):
    """
    Submit a new market order to the exchange.

    :param order_id: The 'id' of the MarketOrder instance to submit to the exchange.
    :param broker_rep_registry_id: The broker representative that is submitting this message to the exchange.
    :return: None
    """

    with Broker.objects.get(rep_ids__registry_id__in=[broker_rep_registry_id]):
        with transaction.atomic():
            with connection_manager("order_management"):

                instruction = (
                    MarketOrder.objects.select_for_update(of=("self",))
                    .select_related("security__trading_status")
                    .get(id=order_id)
                )

                if instruction.status not in [
                    MarketOrder.STATUS_CHOICES.pending,
                    MarketOrder.STATUS_CHOICES.failed,
                ]:
                    # IDEMPOTENCY TEST: Only process pending orders that have not been submitted to the market yet, or
                    # orders that failed to submit on previous attempts.
                    return

                localtime = timezone.localtime()

                if (
                    instruction.security.trading_status.status
                    != SecurityTradingStatus.TRADING_STATUS.open
                ):
                    # Failed
                    instruction.status = MarketOrder.STATUS_CHOICES.failed
                    instruction.status_text = textwrap.shorten(
                        f"Submission failed: {instruction.security.trading_status.get_status_display()} at "
                        f"{localtime:%H:%M:%S} on {localtime:%Y-%m-%d}.",
                        width=64,
                    )
                    # Save only specific fields so that we do not change 'modified' timestamp again.
                    instruction.save(update_fields=["status", "status_text"])

                else:
                    order_msg = instruction.generate_fix_message(
                        connection.protocol.MsgType.NewOrderSingle
                    )

                    num_subscribers = wtfix_settings.REDIS_WTFIX.publish(
                        OrderManagementRedisPubSubApp.SEND_CHANNEL,
                        encoders.to_json(order_msg),
                    )

                    if num_subscribers > 0:
                        # Success
                        instruction.status = MarketOrder.STATUS_CHOICES.submitted
                        instruction.status_text = f"Submitted at {localtime:%H:%M:%S} on {localtime:%Y-%m-%d}."

                        # Save only specific fields so that we do not change 'modified' timestamp again.
                        instruction.save(update_fields=["status", "status_text"])

                        logger.info(f"Processed market order '{instruction}'.")

                        return  # Success: return to avoid catch-all exception below

                    else:
                        # Failed
                        instruction.status = MarketOrder.STATUS_CHOICES.failed
                        instruction.status_text = textwrap.shorten(
                            f"Submission failed: no subscribers available at {localtime:%H:%M:%S} on "
                            f"{localtime:%Y-%m-%d}.",
                            width=64,
                        )
                        # Save only specific fields so that we do not change 'modified' timestamp again.
                        instruction.save(update_fields=["status", "status_text"])

        # We need the 'atomic' block to complete successfully so that status changes can be committed.
        # But we still want the dramatiq task to fail so that it can be re-tried. So raise exception.
        raise ResultError(
            f"Error submitting order '{instruction}': {instruction.status_text}."
        )


# Retry forever, timeout after 5 minutes
@dramatiq.actor(
    retry_when=utils.is_market_open,
    max_backoff=600_000,
    time_limit=FIX_MSG_SAVE_TIMEOUT,
)
def submit_order_cancel_request(order_id, broker_rep_registry_id):
    """
    Submit an order cancellation request to the exchange.

    :param order_id: The 'id' of the MarketOrder instance to submit the cancellation for.
    :param broker_rep_registry_id: The broker representative that is submitting this message to the exchange.
    :return:
    """

    with Broker.objects.get(rep_ids__registry_id__in=[broker_rep_registry_id]):
        with transaction.atomic():
            with connection_manager("order_management"):
                instruction = MarketOrder.objects.select_for_update(of=("self",)).get(
                    id=order_id
                )

                if instruction.status not in [
                    MarketOrder.STATUS_CHOICES.request_cancel,
                    MarketOrder.STATUS_CHOICES.failed,
                ]:
                    # IDEMPOTENCY TEST: Only process orders for which the cancellation has not be acknowledged yet, or
                    # cancellation requests that failed to submit on previous attempts.
                    return

                localtime = timezone.localtime()

                if (
                    instruction.security.trading_status.status
                    != SecurityTradingStatus.TRADING_STATUS.open
                ):
                    # Failed
                    instruction.status = MarketOrder.STATUS_CHOICES.failed
                    instruction.status_text = textwrap.shorten(
                        f"Cancellation failed: {instruction.security.trading_status.get_status_display()} at "
                        f"{localtime:%H:%M:%S} on {localtime:%Y-%m-%d}.",
                        width=64,
                    )
                    # Save only specific fields so that we do not change 'modified' timestamp again.
                    instruction.save(update_fields=["status", "status_text"])

                else:
                    order_msg = instruction.generate_fix_message(
                        connection.protocol.MsgType.OrderCancelRequest
                    )

                    num_subscribers = wtfix_settings.REDIS_WTFIX.publish(
                        OrderManagementRedisPubSubApp.SEND_CHANNEL,
                        encoders.to_json(order_msg),
                    )

                    if num_subscribers > 0:
                        # Success
                        instruction.status = MarketOrder.STATUS_CHOICES.request_cancel
                        instruction.status_text = (
                            f"Cancellation requested at {localtime:%H:%M:%S} on "
                            f"{localtime:%Y-%m-%d}."
                        )

                        # Save only specific fields so that we do not change 'modified' timestamp again.
                        instruction.save(update_fields=["status", "status_text"])

                        logger.info(
                            f"Processed cancellation instruction '{instruction}'."
                        )

                        return  # Success, return to avoid catch-all exception below

                    else:
                        # Failed
                        instruction.status = MarketOrder.STATUS_CHOICES.failed
                        instruction.status_text = textwrap.shorten(
                            f"Cancellation failed: no subscribers available at {localtime:%H:%M:%S} on "
                            f"{localtime:%Y-%m-%d}.",
                            width=64,
                        )
                        # Save only specific fields so that we do not change 'modified' timestamp again.
                        instruction.save(update_fields=["status", "status_text"])

        # We need the 'atomic' block to complete successfully so that status changes can be committed.
        # But we still want the dramatiq task to fail so that it can be re-tried. So raise exception.
        raise ResultError(
            f"Error cancelling order '{instruction}': {instruction.status_text}."
        )


def validate_client_id_from_message(message):
    account_id = str(message.Account)

    if not Account.objects.filter(id=account_id).exists():
        raise ValidationError(
            f"No client record found for broker account ID '{account_id}'."
        )


def check_client_id_from_message(message):
    account_id = str(message.Account)
    if not Account.objects.filter(id=account_id).exists():
        return False
    return True


def _get_trade_report_id_as_int(trade_report_id: str) -> int:
    m = re.match(r"(\d+)\w*", trade_report_id)
    return int(m.group(1))


def _consolidate_audit(audit_errors):
    # Discard audit errors for which a more recent message contained the correct information

    consolidated_audit = {}
    for order_id, audit_details in audit_errors["errors"].items():
        try:
            last_error_trade_report_id = audit_details["trade_report_id"]
            last_ok_trade_report_id = audit_errors["ok"][order_id]["trade_report_id"]

            if last_ok_trade_report_id < last_error_trade_report_id:
                consolidated_audit[order_id] = audit_details

        except KeyError:
            # No 'ok' entry - add to consolidated audit
            consolidated_audit[order_id] = audit_details

    return consolidated_audit


def _process_audit_errors(
    run_number,
    redis_order_ids_msg_received_key,
    *,
    audit_errors_avg_px,
    audit_errors_last_px,
    audit_errors_price,
    audit_errors_no_price,
):
    if audit_errors_avg_px:
        audit_errors_avg_px = _consolidate_audit(audit_errors_avg_px)
        errors = list(audit_errors_avg_px.values())
        if errors:
            with open("audit_errors_avg_px.txt", "a") as f:
                writer = csv.DictWriter(f, list(errors[0].keys()))

                if run_number > 0:
                    # Only write the header once
                    writer.writeheader()

                writer.writerows(errors)

    if audit_errors_last_px:
        audit_errors_last_px = _consolidate_audit(audit_errors_last_px)
        errors = list(audit_errors_last_px.values())
        if errors:
            with open("audit_errors_last_px.txt", "a") as f:
                writer = csv.DictWriter(f, list(errors[0].keys()))

                if run_number > 0:
                    # Only write the header once
                    writer.writeheader()

                writer.writerows(errors)

    if audit_errors_price:
        audit_errors_price = _consolidate_audit(audit_errors_price)
        errors = list(audit_errors_price.values())
        if errors:
            with open("audit_errors_price.txt", "a") as f:
                writer = csv.DictWriter(f, list(errors[0].keys()))

                if run_number > 0:
                    # Only write the header once
                    writer.writeheader()

                writer.writerows(errors)

    if audit_errors_no_price:
        errors = list(audit_errors_no_price.values())
        if errors:
            with open("audit_errors_no_price.txt", "a") as f:
                writer = csv.DictWriter(f, list(errors[0].keys()))

                if run_number > 0:
                    # Only write the header once
                    writer.writeheader()

                writer.writerows(errors)

    if run_number == 2:
        # All updates received, check for Orders for which no FIX messages were received
        order_ids_msg_received = set(
            json.loads(settings.REDIS_TASK_QUEUE.get(redis_order_ids_msg_received_key))
        )

        if not order_ids_msg_received:
            raise RuntimeError(
                "No Execution Report FIX messages were received for the specified reporting period!"
            )

        output_fields = [
            "id",
            "price",
            "last_price",
            "average_price",
            "quantity_filled",
            "last_quantity",
            "quantity_remaining",
            "status",
            "transact_time",
        ]
        errors = MarketOrder.objects.values(*output_fields).exclude(
            Q(id__in=order_ids_msg_received)
            | Q(
                # Orders in the following status will not have a corresponding FIX message as they were
                # never submitted to the market
                status__in=[
                    MarketOrder.STATUS_CHOICES.booked,
                    MarketOrder.STATUS_CHOICES.pending,
                    MarketOrder.STATUS_CHOICES.cancelled_pre_submit,
                ]
            )
        )
        if errors:
            with open("audit_errors_no_fix_msg.txt", "a") as f:
                writer = csv.DictWriter(f, output_fields)
                writer.writeheader()
                writer.writerows(errors)


# Retry every 10 minutes for entire 7-hour trading day
@dramatiq.actor(max_retries=10, max_backoff=600_000, time_limit=FIX_MSG_SAVE_TIMEOUT)
def process_execution_report_messages(redis_queue_key, connection_name):
    """
    Update / create an ExecutionReport (and related MarketOrders) for this message.

    :param redis_queue_key: The name of the Redis list that contains the keys of the Execution Report FIX messages
    (MsgType "8") from the MessageStore to be processed.
    :param connection_name: The name of the FIX connection that this task instruction originated from.
    """
    try:
        with _get_mutex(
            redis_queue_key
        ).acquire():  # Only permit one actor at a time to process the queue

            with connection_manager(connection_name):
                message_key = settings.REDIS_TASK_QUEUE.lpop(redis_queue_key)
                while message_key is not None:
                    message = decoders.from_json(
                        wtfix_settings.REDIS_WTFIX.get(message_key)
                    )
                    if check_client_id_from_message(message):

                        validate_client_id_from_message(message)

                        security_id = str(message.SecurityID)
                        msg_exec_type = str(message.ExecType)

                        if msg_exec_type in [
                            ExecutionReport.EXEC_TYPE_CHOICES.cancelled,
                            ExecutionReport.EXEC_TYPE_CHOICES.replaced,
                        ]:
                            # MarketOrder ID contained in OrigClOrdID field for cancellation reports
                            order_id = str(message.OrigClOrdID)
                        else:
                            order_id = str(message.ClOrdID)

                        with transaction.atomic():
                            if msg_exec_type in [
                                # The exchange can send any of the following types for a 'cleared' trade.
                                ExecutionReport.EXEC_TYPE_CHOICES.cleared,
                                ExecutionReport.EXEC_TYPE_CHOICES.trade,
                                ExecutionReport.EXEC_TYPE_CHOICES.trade_cancel,
                            ]:
                                # Always save the most recent 'cleared' execution reports and associated fees
                                report, created = _update_execution_report(
                                    message, order_id, security_id
                                )

                                if created:
                                    # Update the market order the first time that a 'cleared' execution report is
                                    # persisted to the database with a more recent Trade Report ID. This is a way of
                                    # dealing with the fact that 'cleared' execution reports often share the same
                                    # transaction timestamp (i.e. prevents updating MarketOrders from cleared execution
                                    # reports more than once).
                                    most_recent_report = (
                                        ExecutionReport.objects.filter(
                                            client_order__id=report.client_order_id
                                        )
                                        .only("trade_report_id")
                                        .order_by("trade_report_id")
                                        .last()
                                    )

                                    if _get_trade_report_id_as_int(
                                        report.trade_report_id
                                    ) >= _get_trade_report_id_as_int(
                                        most_recent_report.trade_report_id
                                    ):
                                        _update_market_order(
                                            message,
                                            order_id,
                                            security_id,
                                            force_update=True,
                                        )

                            else:
                                # Update market order from all other execution reports - uses transaction timestamp to find
                                # the most recent one.
                                _update_market_order(
                                    message,
                                    order_id,
                                    security_id,
                                )

                    message_key = settings.REDIS_TASK_QUEUE.lpop(redis_queue_key)

    except RateLimitExceeded as e:
        # Another worker is already processing the queue.
        if settings.REDIS_TASK_QUEUE.llen(redis_queue_key) > 0:
            # There are more elements in the queue to be processed - re-queue worker.
            raise e
        # Implicit: queue has already been processed in its entirety - nothing more to do.

    except Exception as e:
        # Put the message back on the queue if errors of any kind occur.
        settings.REDIS_TASK_QUEUE.rpush(redis_queue_key, message_key)
        logger.error(
            f"Error trying to process execution report message: {e}.",
            extra={"message_content": message},
        )
        raise e


# Retry every 10 minutes for entire 7-hour trading day
@dramatiq.actor(max_retries=47, max_backoff=600_000, time_limit=FIX_MSG_SAVE_TIMEOUT)
def audit_execution_report_messages(
    redis_queue_key,
    redis_mass_request_run_count_key,
    redis_order_ids_msg_received_key,
    connection_name,
):
    """
    Audit ExecutionReports as they come in to check for variances and inconsistencies. Used to check for inconsistencies
    between FIX messages and for variances to local state when the exchange changes master data without transmitting
    official 'trade correction' messages :(

    :param redis_queue_key: The name of the Redis list that contains the keys of the Execution Report FIX messages
    (MsgType "8") from the MessageStore to be processed.
    :param connection_name: The name of the FIX connection that this task instruction originated from.
    """
    try:
        with _get_mutex(
            redis_queue_key
        ).acquire():  # Only permit one actor at a time to process the queue

            run_number = settings.REDIS_TASK_QUEUE.incr(
                redis_mass_request_run_count_key
            )

            audit_errors_avg_px = {"errors": {}, "ok": {}}
            audit_errors_last_px = {"errors": {}, "ok": {}}
            audit_errors_price = {"errors": {}, "ok": {}}
            audit_errors_no_price = {}

            try:
                # Get list of Order ID's for which Execution Reports have been received so far...
                order_ids_msg_received = set(
                    json.loads(
                        settings.REDIS_TASK_QUEUE.get(redis_order_ids_msg_received_key)
                    )
                )
            except TypeError:
                # No Execution Reports received yet - initialize a new set.
                order_ids_msg_received = set()

            with connection_manager(connection_name):

                message_key = settings.REDIS_TASK_QUEUE.lpop(redis_queue_key)
                while message_key is not None:
                    message = decoders.from_json(
                        wtfix_settings.REDIS_WTFIX.get(message_key)
                    )

                    # DEBUG: limit processing to the specified Order ID.
                    # if str(message.ClOrdID) != "PExVn9npPPUHkgFadfUDBJ":
                    #     message_key = settings.REDIS_TASK_QUEUE.lpop(redis_queue_key)
                    #     continue

                    msg_exec_type = str(message.ExecType)

                    if msg_exec_type in [
                        ExecutionReport.EXEC_TYPE_CHOICES.cancelled,
                        ExecutionReport.EXEC_TYPE_CHOICES.replaced,
                    ]:
                        # MarketOrder ID contained in OrigClOrdID field for cancellation reports
                        order_id = str(message.OrigClOrdID)
                    else:
                        order_id = str(message.ClOrdID)

                    with transaction.atomic():

                        # Update market order from execution report.
                        _audit_market_order(
                            message,
                            order_id,
                            order_ids_msg_received=order_ids_msg_received,
                            audit_errors_avg_px=audit_errors_avg_px,
                            audit_errors_last_px=audit_errors_last_px,
                            audit_errors_price=audit_errors_price,
                            audit_errors_no_price=audit_errors_no_price,
                        )

                    message_key = settings.REDIS_TASK_QUEUE.lpop(redis_queue_key)

            # Update list of processed Order IDs
            settings.REDIS_TASK_QUEUE.set(
                redis_order_ids_msg_received_key,
                json.dumps(list(order_ids_msg_received)),
            )

            _process_audit_errors(
                run_number,
                redis_order_ids_msg_received_key,
                audit_errors_avg_px=audit_errors_avg_px,
                audit_errors_last_px=audit_errors_last_px,
                audit_errors_price=audit_errors_price,
                audit_errors_no_price=audit_errors_no_price,
            )

    except RateLimitExceeded as e:
        # Another worker is already processing the queue.
        if settings.REDIS_TASK_QUEUE.llen(redis_queue_key) > 0:
            # There are more elements in the queue to be processed - re-queue worker.
            raise e
        # Implicit: queue has already been processed in its entirety - nothing more to do.

    except Exception as e:
        # Put the message back on the queue if errors of any kind occur.
        settings.REDIS_TASK_QUEUE.rpush(redis_queue_key, message_key)
        logger.error(
            f"Error trying to process execution report message: {e}.",
            extra={"message_content": message},
        )
        raise e


# Retry every 10 minutes for entire 7-hour trading day
@dramatiq.actor(max_retries=47, max_backoff=600_000, time_limit=FIX_MSG_SAVE_TIMEOUT)
def process_cancellation_rejection(message_key, connection_name):
    """
    Process a cancellation request rejection.

    :param message_key: The key that was used to persist the Order Cancel Reject FIX message (MsgType "9") in
    the MessageStore.
    :param connection_name: The name of the FIX connection that this task instruction originated from.
    """
    with connection_manager(connection_name):
        message = decoders.from_json(wtfix_settings.REDIS_WTFIX.get(message_key))

        client_order_id = str(message.OrigClOrdID)

        with transaction.atomic():
            order = MarketOrder.objects.select_for_update(of=("self",)).get(
                id=client_order_id
            )

            order.status = str(message.OrdStatus)
            order.status_text = (
                f"{message.Text}: {message.CxlRejReason} "
                f"({argo.mappings.ORDER_CANCEL_REJECT_REASONS.get(int(message.CxlRejReason), 'Unknown')})"
            )

            order.save()


def _process_market_cancellations(message, previous_last_price, order):
    """
    Set order status to 'cancelled' if the market triggered a cancellation on their side (trade_cancel)
    """
    try:
        if message.ExecType == ExecutionReport.EXEC_TYPE_CHOICES.trade_cancel or (
            message.ExecType == ExecutionReport.EXEC_TYPE_CHOICES.order_status
            and str(message.OrdStatus) == MarketOrder.STATUS_CHOICES.cancelled
        ):
            # Cancelled by administrator! Also cancel the order on our side.
            # The exchange always sets the last price to zero in the cancellation FIX message, so we need to
            # keep the last price that we received as part of any cleared execution reports.
            if previous_last_price:
                order.last_price = previous_last_price
            order.status = MarketOrder.STATUS_CHOICES.cancelled
            logger.warning(
                f"Order {order} has been cancelled by the market ({message})."
            )
    except TagNotFound:
        # No execution type - ignore
        pass

    return order


def _process_trade_corrections(message, order):
    """
    Process corrections to order price and quantity.
    """
    try:
        if message.ExecType == ExecutionReport.EXEC_TYPE_CHOICES.trade_correct:
            # Order corrected! Use new price and quantity
            try:
                if message.LastPx is not None:
                    order.price = int(
                        utils.round_decimal(Decimal(message.LastPx.value)) / 100
                    )  # Convert price to Rands
            except TagNotFound:
                pass

            try:
                if message.LastQty is not None:
                    order.quantity = int(message.LastQty)
            except TagNotFound:
                pass
            logger.warning(
                f"Order {order} has been corrected by the market ({message})."
            )

    except TagNotFound:
        # Nothing to do
        pass

    return order


def _preserve_pending_cancellations(message, previous_status, order):
    """
    Retain status of pending cancellations / failures so that they can be retried by Dramatiq actors if required.
    """
    is_cancellation_pending = previous_status in [
        MarketOrder.STATUS_CHOICES.failed,
        MarketOrder.STATUS_CHOICES.request_cancel,
    ]

    if is_cancellation_pending and order.can_be_cancelled:
        # (a) Either the Dramatiq task to process this order cancellation has failed; or
        #
        # (b) A cancellation has not been processed yet
        #
        # Set status back to what it was so that the Dramatiq task that has been scheduled and is
        # waiting to execute can process the cancellation.
        order.status = previous_status
        logger.warning(
            f"Resetting status for {order} to '{previous_status}' so that it can be retried."
        )

    return order


def _do_avg_px_audit(order, message, audit_errors):
    try:
        trade_report_id = _get_trade_report_id_as_int(str(message.TradeReportID))
    except TagNotFound:
        # No trade report ID available - use default
        trade_report_id = 0

    try:
        last_error_msg = audit_errors["errors"][order.id]["trade_report_od"]
        if last_error_msg > trade_report_id:
            # A more recent message containing errors has already been received - ignore
            return None
    except KeyError:
        # No errors recorded for this order so far - continue
        pass

    msg_transact_time = fix_utils.datetime_from_fix_value(str(message.TransactTime))
    msg_avg_px = Decimal(str(message.AvgPx))

    if (order.average_price or msg_avg_px) and (order.average_price != msg_avg_px):
        logger.warning(
            f"Found order with incorrect 'average price': {order.id}: {order.average_price} "
            f"(should be: {msg_avg_px})"
        )

        # Also gauge the difference in the reported total trade value
        try:
            order_trade_value = order.average_price * order.quantity_filled
        except TypeError:
            order_trade_value = Decimal(0)

        msg_trade_value = msg_avg_px * Decimal(str(message.CumQty))

        audit_errors["errors"][order.id] = {
            "order_id": order.id,
            "trade_report_id": trade_report_id,
            "order_type": order.type,
            "order.average_price": order.average_price,
            "msg_average_price": msg_avg_px,
            "order_trade_value": order_trade_value,
            "msg_trade_value": msg_trade_value,
            "order_transact_time": order.transact_time,
            "msg_transact_time": msg_transact_time,
            "message": "".join(format(message, "t").splitlines()),
        }
    else:
        try:
            last_ok_msg = audit_errors["ok"][order.id]["trade_report_id"]
            if last_ok_msg < trade_report_id:
                # A more recent message with containing correct information has already been received - ignore
                audit_errors["ok"][order.id] = {"trade_report_id": trade_report_id}
        except KeyError:
            # No 'ok' entry yet = add it now!
            audit_errors["ok"][order.id] = {"trade_report_id": trade_report_id}

    return None


def _do_last_px_audit(order, message, audit_errors):
    if message.OrdStatus == MarketOrder.STATUS_CHOICES.cancelled:
        # Exchange does not include price information for cancelled orders
        return None

    try:
        trade_report_id = _get_trade_report_id_as_int(str(message.TradeReportID))
    except TagNotFound:
        # No trade report ID available - use default
        trade_report_id = 0

    try:
        last_error_msg = audit_errors["errors"][order.id]["trade_report_od"]
        if last_error_msg > trade_report_id:
            # A more recent message containing errors has already been received - ignore
            return None
    except KeyError:
        # No errors recorded for this order so far - continue
        pass

    msg_transact_time = fix_utils.datetime_from_fix_value(str(message.TransactTime))
    msg_last_px = Decimal(str(message.LastPx))

    if (order.last_price or msg_last_px) and (order.last_price != msg_last_px):
        # Exchange has changed the last price! Need to update corresponding order...
        logger.warning(
            f"Found order with incorrect 'last price': {order.id}: {order.last_price} "
            f"(should be: {msg_last_px})"
        )
        audit_errors["errors"][order.id] = {
            "order_id": order.id,
            "trade_report_id": trade_report_id,
            "order_type": order.type,
            "order_last_price": order.last_price,
            "msg_last_price": msg_last_px,
            "order_transact_time": order.transact_time,
            "msg_transact_time": msg_transact_time,
            "message": "".join(format(message, "t").splitlines()),
        }
    else:
        try:
            last_ok_msg = audit_errors["ok"][order.id]["trade_report_id"]
            if last_ok_msg < trade_report_id:
                # A more recent message with containing correct information has already been received - ignore
                audit_errors["ok"][order.id] = {"trade_report_id": trade_report_id}
        except KeyError:
            # No 'ok' entry yet = add it now!
            audit_errors["ok"][order.id] = {"trade_report_id": trade_report_id}

    return None


def _do_price_audit(order, message, *, audit_errors_price, audit_errors_no_price):
    msg_transact_time = fix_utils.datetime_from_fix_value(str(message.TransactTime))

    try:
        msg_price = Decimal(str(message.Price)) / 100
    except TagNotFound:
        if str(message.OrdStatus) in [
            MarketOrder.STATUS_CHOICES.cancelled,
            MarketOrder.STATUS_CHOICES.rejected,
        ]:
            # Market does not include price information in FIX messages of orders that
            # have been cancelled or rejected.
            return None

        if str(message.OrderType == "1"):
            # 'Market' orders do not have price information - ignore
            return None

        logger.warning(f"No price available for order '{order.id}'!")
        audit_errors_no_price[order.id] = {
            "order_id": order.id,
            "order_type": order.type,
            "order_price": order.price,
            "order_transact_time": order.transact_time,
            "msg_transact_time": msg_transact_time,
            "message": "".join(format(message, "t").splitlines()),
        }

        # No use checking price any further
        return None

    try:
        trade_report_id = _get_trade_report_id_as_int(str(message.TradeReportID))
    except TagNotFound:
        # No trade report ID available - use default
        trade_report_id = ""

    try:
        last_error_msg = audit_errors_price["errors"][order.id]["trade_report_od"]
        if last_error_msg > trade_report_id:
            # A more recent message containing errors has already been received - ignore
            return None
    except KeyError:
        # No errors recorded for this order so far - continue
        pass

    if (order.price or msg_price) and (
        utils.round_decimal(order.price) != utils.round_decimal(msg_price)
    ):
        # Exchange has changed the price! Need to update corresponding order...
        logger.warning(
            f"Found order with incorrect 'price': {order.id}: {order.price} "
            f"(should be: {msg_price})"
        )
        audit_errors_price["errors"][order.id] = {
            "order_id": order.id,
            "trade_report_id": trade_report_id,
            "order_type": order.type,
            "order_price": order.price,
            "msg_price": msg_price,
            "order_transact_time": order.transact_time,
            "msg_transact_time": msg_transact_time,
            "message": "".join(format(message, "t").splitlines()),
        }
    else:
        try:
            last_ok_msg = audit_errors_price["ok"][order.id]["trade_report_id"]
            if last_ok_msg < trade_report_id:
                # A more recent message with containing correct information has already been received - ignore
                audit_errors_price["ok"][order.id] = {
                    "trade_report_id": trade_report_id
                }
        except KeyError:
            # No 'ok' entry yet = add it now!
            audit_errors_price["ok"][order.id] = {"trade_report_id": trade_report_id}

    return None


def _update_market_order(message, order_id, security_id, force_update: bool = False):
    """
    Update a market order from the execution report message.

    :param message: An Execution Report (MsgType=8) FIX message
    :param order_id: The MarketOrder ID that this report relates to.
    :param security_id: The Security that this order relates to.
    :param force_update: Set to True to ignore the message transaction time and always update the market
                         order based on the message.
    """

    # TODO: Need to activate the correct broker here if we ever have more than one.
    # Add TargetCompID to Broker model so that messages can be cross-referenced with brokers?
    with Broker.objects.all().first() as broker:
        try:
            order = MarketOrder.objects.select_for_update(of=("self",)).get(id=order_id)
            msg_transact_time = fix_utils.datetime_from_fix_value(
                str(message.TransactTime)
            )
            # Determine if this execution report should be used to update the order
            if order.status == MarketOrder.STATUS_CHOICES.submitted:
                # Always update newly submitted orders with information received from the market
                force_update = True

            elif order.status == MarketOrder.STATUS_CHOICES.request_cancel:
                if str(message.OrdStatus) == MarketOrder.STATUS_CHOICES.cancelled:
                    # Always process successful cancellations
                    force_update = True

            if (
                not force_update
                and order.transact_time
                and order.transact_time >= msg_transact_time
            ):
                # A more recent transaction from the market has already been used to update the order - ignore
                return

            fields = MarketOrder.get_field_defaults_from_fieldmap(message)

            try:
                del fields["id"]  # Never overwrite the order ID
            except KeyError:
                # No ID available - ignore
                pass

            # Keep copies of current status for comparison later on
            previous_status = copy.copy(order.status)
            previous_last_price = copy.copy(order.last_price)
            previous_quantity_filled = copy.copy(order.quantity_filled)

            # Update order from message
            for field, value in fields.items():
                if not value:
                    # Don't clear existing field values
                    continue

                if field == "price":
                    value = float(value) / 100  # Convert price to Rands

                setattr(order, field, value)

            # Post-process order to handle edge cases :(
            order = _preserve_pending_cancellations(message, previous_status, order)
            order = _process_market_cancellations(message, previous_last_price, order)
            order = _process_trade_corrections(message, order)

            order.save()
            filled_change = Decimal(order.quantity_filled) - Decimal(
                previous_quantity_filled
            )

            if filled_change > Decimal(0.00):
                # Send SMS notifications as order is filled.
                side = (
                    "bought" if order.side == MarketOrder.SIDE_CHOICES.buy else "sold"
                )

                tasks.send_text_message.send(
                    order.account.client.id,
                    f"{broker.name} service desk: you have {side} "
                    f"{intcomma(utils.round_decimal(filled_change, decimals=0))} {order.security.symbol} "
                    f"@ R {utils.round_decimal(Decimal(str(message.LastPx)) / 100)}",
                )

        except MarketOrder.DoesNotExist:
            _create_historical_market_order(message, security_id)


def _audit_market_order(
    message,
    order_id,
    *,
    order_ids_msg_received,
    audit_errors_avg_px,
    audit_errors_last_px,
    audit_errors_price,
    audit_errors_no_price,
):
    """
    Audit a market order to look for variances relative to the execution report message.

    :param message: An Execution Report (MsgType=8) FIX message
    :param order_id: The MarketOrder ID that this report relates to.
    """

    # TODO: Need to activate the correct broker here if we ever have more than one.
    # Add TargetCompID to Broker model so that messages can be cross-referenced with brokers?
    with Broker.objects.all().first():
        try:
            order = MarketOrder.objects.get(id=order_id)

            _do_avg_px_audit(order, message, audit_errors_avg_px)
            _do_last_px_audit(order, message, audit_errors_last_px)
            _do_price_audit(
                order,
                message,
                audit_errors_price=audit_errors_price,
                audit_errors_no_price=audit_errors_no_price,
            )

            order_ids_msg_received.add(order.id)

        except MarketOrder.DoesNotExist:
            # Order not created yet. Should only happen if the Dramatiq task for running `_update_market_order` is
            # still busy processing. Log warning and look for the order again on the next iteration.
            logger.warning(f"{order} not created yet! Cannot perform audit...")


def _create_historical_market_order(message, security_id):
    """
    Create a historical market order from the provided execution report.

    Allows the system to keep track of orders that were placed by external systems for all registered Clients.

    :param message: An Execution Report (MsgType=8) FIX message
    :param security_id: The Security that this order relates to.
    :return the newly created MarketOrder
    """
    order_details = {
        "security_id": security_id,
        "quantity": str(message.CumQty),  # Default to 'CumQty'.
        "price": 0,  # Default to 0.
    }

    for field, value in MarketOrder.get_field_defaults_from_fieldmap(message).items():
        if value:
            if field == "price":
                value = float(value) / 100  # Convert price to Rands

            order_details[field] = value

    return MarketOrder.objects.create(**order_details)


def _update_execution_report(message, order_id, security_id):
    """
    Update the execution report information.

    :param message: An Execution Report (MsgType=8) FIX message
    :param order_id: The MarketOrder that this report relates to.
    :param security_id: The Security that this order relates to.
    :return: A tuple consisting of the created / updated report, and a boolean to indicate if the report was
    created (True) or updated (False).
    """

    # TODO: Need to activate the correct broker here if we ever have more than one.
    # Add TargetCompID to Broker model so that messages can be cross-referenced with brokers?
    with Broker.objects.all().first():

        if str(message.ExecType) not in [
            # The exchange can send any of the following types when a trade is 'cleared'.
            ExecutionReport.EXEC_TYPE_CHOICES.cleared,
            ExecutionReport.EXEC_TYPE_CHOICES.trade,
            ExecutionReport.EXEC_TYPE_CHOICES.trade_cancel,
        ]:
            raise ValidationError(
                f"Only Execution Reports of type '{ExecutionReport.EXEC_TYPE_CHOICES.cleared}' can be used to update "
                f"database entries!"
            )

        defaults = {
            "client_order_id": order_id,
            "security_id": security_id,
            "price": 0,  # Default to 0.
        }

        defaults.update(
            {
                field: value
                for field, value in ExecutionReport.get_field_defaults_from_fieldmap(
                message
            ).items()
                if value
            }
        )

        report, created = ExecutionReport.objects.update_or_create(
            client_order_id=order_id,
            order_id=defaults.pop("order_id", None),  # Order IDs cannot change
            trade_report_id__in=[
                defaults.get("trade_report_id", ""),
                "",
            ],  # Always update trade report IDs
            defaults=defaults,
        )

        history_model = report.history.model
        latest_history = history_model.objects.filter(id=report.id).latest('history_date')
        latest_history.history_user = get_system_user()

        if created:
            latest_history.history_change_reason = f"ExecutionReport created from task _update_execution_report"
        else:
            latest_history.history_change_reason = f"ExecutionReport updated from task _update_execution_report"

        latest_history.save()

        try:
            fees = message.NoMiscFees
        except TagNotFound:
            # Early return: no fees available for this execution report - skip fee creation.
            return report, created

        for fee in fees.instances:
            obj, created = Fee.objects.update_or_create(
                execution_report_id=report.id,
                type=str(fee.MiscFeeType),
                defaults={"amount": float(fee.MiscFeeAmt)},
            )

            history_model = obj.history.model
            latest_history = history_model.objects.filter(id=obj.id).latest('history_date')
            latest_history.history_user = get_system_user()

            if created:
                latest_history.history_change_reason = f"Fee created from task _update_execution_report"
            else:
                latest_history.history_change_reason = f"Fee updated from task _update_execution_report"

            latest_history.save()

        return report, created
