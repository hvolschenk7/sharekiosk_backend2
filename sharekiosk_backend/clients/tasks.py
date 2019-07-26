import logging

import dramatiq
from django.conf import settings
from django.core.validators import EMPTY_VALUES
from django.db import connection

from sharekiosk_backend.brokers.models import Broker, RepresentativeID
from sharekiosk_backend.clients.models import MarketOrder
from sharekiosk_backend.core import utils
from sharekiosk_backend.market.tasks import FIX_MSG_SAVE_TIMEOUT

logger = logging.getLogger(__name__)


@dramatiq.actor(
    retry_when=utils.is_market_open,
    max_backoff=600_000,
    time_limit=FIX_MSG_SAVE_TIMEOUT,
)
def check_auto_approve(order_id):

    order = MarketOrder.objects.get(id=order_id)

    price_ok, value_ok = False, False
    price_variance = None
    value_exceeded_by = None

    if settings.AUTO_APPROVE_PRICE_THRESHOLD >= 0:

        ref_price = order.security.last_traded_price
        if ref_price not in EMPTY_VALUES:
            price_variance = utils.round_decimal(
                abs(1 - (order.price / ref_price)), decimals=2
            )
            price_ok = price_variance <= settings.AUTO_APPROVE_PRICE_THRESHOLD
    else:
        price_ok = True

    if settings.AUTO_APPROVE_VALUE_THRESHOLD >= 0:
        value_exceeded_by = (
            order.trade_value_estimate - settings.AUTO_APPROVE_VALUE_THRESHOLD
        )
        value_ok = value_exceeded_by <= 0
    else:
        value_ok = True

    if price_ok and value_ok:

        broker_id = Broker.objects.values_list("id", flat=True).get(
            schema_name=connection.schema_name
        )

        MarketOrder.submit(
            order.id, RepresentativeID.get_default_broker_rep_registry_id(broker_id)
        )

    else:
        order._send_team_manual_approval_required_notification(
            price_variance=price_variance, value_exceeded_by=value_exceeded_by
        )
