import time
from datetime import datetime
from decimal import Decimal
import dramatiq
import logging

from allauth.account.adapter import get_adapter
from django_tenants.utils import get_public_schema_name
from django.conf import settings
from django.conf import settings as django_settings
from django.core.validators import EMPTY_VALUES
from django.core.mail import EmailMessage
from django.db import connection
from django.template.loader import render_to_string
from django.urls import reverse
from weasyprint import HTML

from sharekiosk_backend.auth import utils as auth_utils
from sharekiosk_backend.brokers.models import RepresentativeID, Broker
from sharekiosk_backend.core import utils



logger = logging.getLogger(__name__)


# Give up after 63.75 minutes. Timeout after 30 seconds
@dramatiq.actor(max_retries=8, time_limit=30_000)
def send_contract_note(order_id, broker_id=None):
    from sharekiosk_backend.clients.models import MarketOrder
    from sharekiosk_backend.market.models_import_conflicts import Fee

    order = MarketOrder.objects.get(id=order_id)

    with get_broker_or_default(broker_id) as broker:
        report_ids = order.execution_reports.values("id", "client_order_id")
        fee_breakdown = Fee.get_aggregate_fees(report_ids)[order.id]

        # If the fee breakdown is empty we should re-queue this task: it might just be that the ExecutionReport FIX
        # message containing the fees for the order has not arrived / been processed yet.
        if fee_breakdown is None or len(fee_breakdown) == 0:
            # Raise exception to cancel the task and requeue it
            raise Exception(f"No fees exist for order {order_id}")

        trade_value = Decimal(order.quantity_filled) * Decimal(order.average_price)

        if order.side == MarketOrder.SIDE_CHOICES.sell:
            total_value = trade_value - Decimal(fee_breakdown["total"][1])
        else:
            total_value = trade_value + Decimal(fee_breakdown["total"][1])

        # Determine the last fill / partial fill that took place for this order
        last_trade_date = (
            order.execution_reports.order_by("transact_time")
            .values_list("transact_time", flat=True)
            .last()
        )

        ctx = {
            "broker": broker,
            "order": order,
            "last_trade_date": last_trade_date,
            "fees": fee_breakdown,
            "trade_value": trade_value,
            "total_value": total_value,
        }

        # Generate contract note PDF
        html_string = render_to_string("clients/contract_note.html", ctx)

        html = HTML(string=html_string, base_url=settings.STATIC_URL_PREFIX)
        attachment = html.write_pdf()

        email_template = "clients/email/contract_note"

        get_adapter().send_mail(
            email_template, order.account.client.user.email, ctx, [attachment]
        )


@dramatiq.actor(
    max_backoff=600_000, time_limit=30_000
)  # Retry at least every 10 minutes for up to 155.75 minutes
def check_auto_approve(order_id, broker_id=None):
    from sharekiosk_backend.clients.models import MarketOrder

    order = MarketOrder.objects.get(id=order_id)

    with get_broker_or_default(broker_id):
        if order.status != MarketOrder.STATUS_CHOICES.booked:
            # Nothing to do
            return

        price_ok, value_ok = False, False
        price_threshold = utils.round_decimal(
            django_settings.AUTO_APPROVE_PRICE_THRESHOLD
        )
        price_variance = None

        value_threshold = utils.round_decimal(
            django_settings.AUTO_APPROVE_VALUE_THRESHOLD
        )
        value_exceeded_by = None

        if price_threshold >= 0:

            ref_price = order.security.last_traded_price
            if ref_price not in EMPTY_VALUES:
                price_variance = utils.round_decimal(
                    abs(1 - (order.price / ref_price)), decimals=2
                )
                price_ok = price_variance <= price_threshold
        else:
            price_ok = True

        if value_threshold >= 0:
            value_exceeded_by = order.trade_value_estimate - value_threshold
            value_ok = value_exceeded_by <= 0
        else:
            value_ok = True

        if price_ok and value_ok:

            MarketOrder.submit(
                order.id, RepresentativeID.get_default_broker_rep_registry_id(broker_id)
            )

        else:
            _send_team_manual_approval_required_notification(
                order,
                price_variance=price_variance,
                value_exceeded_by=value_exceeded_by,
            )


# Utility function used for check_auto_approve()
def _send_team_manual_approval_required_notification(
    order, price_variance=None, value_exceeded_by=None
):
    from sharekiosk_backend.clients.models import JuristicPersonModel

    # Email notifying team members that an order requires manual approval.
    ctx = {"order": order}

    email_template = "clients/email/manual_approval_required_notification"

    users = auth_utils.get_manual_order_approval_required_notification_recipients()
    for user in users:
        user_name = user.get_short_name()
        if user_name == JuristicPersonModel.DEFAULT_NAME:
            user_name = "team member"

        ctx["broker"] = Broker.objects.get(id=connection.tenant.id)
        ctx["user_name"] = user_name
        ctx["price_threshold"] = utils.round_decimal(
            django_settings.AUTO_APPROVE_PRICE_THRESHOLD * 100
        )
        ctx["price_variance"] = price_variance * 100
        ctx["value_threshold"] = utils.round_decimal(
            django_settings.AUTO_APPROVE_VALUE_THRESHOLD
        )
        ctx["value_exceeded_by"] = value_exceeded_by
        ctx["client_order_detail_url"] = (
            f"{django_settings.STATIC_URL_PREFIX}"
            f"{reverse('clients:market_order_detail', kwargs={'id': order.id})}"
        )

        get_adapter().send_mail(email_template, user.email, ctx)


def get_clients_outstanding_documentation():
    from sharekiosk_backend.clients.models import Client
    clients = Client.objects.not_fica_compliant()
    client_outstanding_doc = {}
    count = 0
    for client in clients:
        client_doc = {}
        outstanding_docs = client.juristic_person.get_outstanding_document_types()
        docs = []
        if len(outstanding_docs) > 0:
            for outstanding_doc in outstanding_docs:
                docs.append(outstanding_doc.type)
            if client.mandate_approved_at and client.mandate_signature_mode:
                if 'Client mandate' in docs:
                    docs.remove('Client mandate')
            client_doc["client"] = client
            client_doc["outstanding_docs"] = docs
            client_outstanding_doc[count] = client_doc
            count += 1

    return client_outstanding_doc

@dramatiq.actor(max_retries=0)
def send_outstanding_documentation_notification():
    clients_with_outstanding_docs = get_clients_outstanding_documentation()

    email_template = "clients/email/outstanding_documentation_notification"
    broker = Broker.objects.get(schema_name=connection.tenant.schema_name)
    connection.tenant = broker
    for client in clients_with_outstanding_docs:
        if clients_with_outstanding_docs[client]['client'].user.is_active:
            ctx = {"client": clients_with_outstanding_docs[client]['client'],
                   "outstanding_docs": ', '.join(clients_with_outstanding_docs[client]['outstanding_docs']),
                   "client_document_upload_url": (
                       f"{django_settings.STATIC_URL_PREFIX_TRADING}/page,Client.OutstandingDocument"
                   ),
                   "broker": connection.tenant
                   }
            client_email = clients_with_outstanding_docs[client]['client'].user.email
            get_adapter().send_mail(email_template, client_email, ctx)
            time.sleep(30)


# Utility function used for check_auto_approve() and send_contract_note()
# TODO: Supplying a broker should always be required - it is not safe to assume the default broker would be appropriate.
def get_broker_or_default(broker_id):
    if broker_id is None:
        logger.info(f"No broker ID provided, defaulting to '{broker_id}'...")
        return Broker.objects.get(schema_name=get_public_schema_name())
    else:
        return Broker.objects.get(id=broker_id)
