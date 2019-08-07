import logging

import redis
import dramatiq
import json
import base64
from decimal import Decimal

from django.core.mail import EmailMessage, EmailMultiAlternatives
from django.conf import settings
from django.utils.text import slugify
from allauth.account.adapter import get_adapter
from django.template.loader import render_to_string
from weasyprint import HTML
from django.db import connection


logger = logging.getLogger(__name__)


# * This max_retries and time_limt should be iterated to find a good number
# * May need to look into different backoff times as well?
@dramatiq.actor(max_retries=8, time_limit=30_000)
def send_contract_note(orderId):
    # Hopefully we can refactor these imports out at some point
    from sharekiosk_backend.clients.models import MarketOrder
    from sharekiosk_backend.market.models_import_conflicts import Fee

    order = MarketOrder.objects.get(id=orderId)

    broker = connection.tenant

    report_ids = order.execution_reports.values("id", "client_order_id")
    fee_breakdown = Fee.get_aggregate_fees(report_ids)[order.id]
    
    if (not fee_breakdown):
        # Raise exception to cancel the task and requeue it
        raise Exception(f'No fees exist for order {orderId}')

    trade_value = Decimal(order.quantity_filled) * Decimal(order.average_price)

    if order.side == MarketOrder.SIDE_CHOICES.sell:
        total_value = trade_value - Decimal(fee_breakdown["total"][1])
    else:
        total_value = trade_value + Decimal(fee_breakdown["total"][1])

    ctx = {
        "broker": broker,
        "order": order,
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
        email_template, order.client.user.email, ctx, [attachment]
    )