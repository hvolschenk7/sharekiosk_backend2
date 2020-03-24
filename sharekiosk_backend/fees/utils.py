from decimal import Decimal

from django.conf import settings

from sharekiosk_backend.core import utils
from sharekiosk_backend.market.models import FIXOrderMixin

"""
    tv = 1000
    bc = 6
    ec = 8
    stt = 2.5
    ipl = 0.1
    tf = 14
    tv = 2.1
    ttv(buy) = 1018.6
    ttv(sell) = 1000 - 14 - 0.1  - 2.1
"""


def calc_fee_estimate(
    quantity, price, side, client_group_id, max_fee_override: bool = None
):
    """
    Provide an estimate of the fees that would apply for the given input parameters

    :param max_fee_override: True if the maximum fee band should always be applied when calculating estimates.
    :return: A dictionary containing the detailed fee breakdown.
    """
    from sharekiosk_backend.fees.models import BrokerCommission, STT, VAT, ExchangeFee, IPL
    from sharekiosk_backend.clients.models import ClientGroup, MarketOrder

    side = str(side)

    trade_value = utils.round_decimal(Decimal(quantity) * Decimal(price))

    if max_fee_override is None:
        max_fee_override = settings.MAX_FEE_OVERRIDE

    broker_commission = utils.round_decimal(
        BrokerCommission.objects.calc_commission(
            trade_value, client_group_id, max_fee_override=max_fee_override
        )
    )

    exchange_fees = utils.round_decimal(
        ExchangeFee.objects.calc_fee(trade_value, max_fee_override=max_fee_override)
    )

    stt = (
        utils.round_decimal(STT.objects.calc_stt(trade_value))
        if side == FIXOrderMixin.SIDE_CHOICES.buy
        else Decimal(0.00)
    )

    ipl = utils.round_decimal(IPL.objects.calc_ipl(trade_value))

    total_fees = broker_commission + exchange_fees
    total_vat = utils.round_decimal(VAT.objects.calc_vat(total_fees))

    if side == MarketOrder.SIDE_CHOICES.buy:
        total_trade_value = trade_value + total_fees + total_vat + stt + ipl
    elif side == MarketOrder.SIDE_CHOICES.sell:
        total_trade_value = trade_value - total_fees - ipl - total_vat + stt
    else:
        raise ValueError(
            f"Unknown order side '{side}'. Expected one of {MarketOrder.SIDE_CHOICES}."
        )

    total_trade_value = utils.round_decimal(total_trade_value)

    fee_details = {
        "trade_value": trade_value,
        "broker_commission": broker_commission,
        "exchange_fees": exchange_fees,
        "stt": stt,
        "ipl": ipl,
        "client_group_id": client_group_id,
        "client_group_name": ClientGroup.objects.values_list("name", flat=True).get(
            id=client_group_id
        ),
        "total_fees": total_fees,
        "total_vat": total_vat,
        "total_trade_value": total_trade_value,
    }

    return fee_details
