from decimal import Decimal

from atrade_backend.core import utils
from atrade_backend.market.models import FIXOrderMixin


def calc_fee_estimate(quantity, price, side, client_group_id):
    """
    Provide an estimate of the fees that would apply for the given input parameters

    :return: A dictionary containing the detailed fee breakdown.
    """
    from atrade_backend.fees.models import BrokerCommission, STT, VAT, ExchangeFee
    from atrade_backend.clients.models import ClientGroup, MarketOrder

    side = str(side)

    trade_value = Decimal(quantity) * Decimal(price)
    broker_commission = BrokerCommission.objects.calc_commission(
        trade_value, client_group_id
    )
    broker_commission_vat = VAT.objects.calc_vat(broker_commission)

    exchange_fees = ExchangeFee.objects.calc_fee(trade_value)
    exchange_fees_vat = VAT.objects.calc_vat(exchange_fees)

    stt = (
        STT.objects.calc_stt(trade_value)
        if side == FIXOrderMixin.SIDE_CHOICES.buy
        else Decimal(0.00)
    )

    total_fees = broker_commission + broker_commission_vat + exchange_fees + exchange_fees_vat + stt

    if side == MarketOrder.SIDE_CHOICES.buy:
        total_trade_value = trade_value + total_fees
    elif side == MarketOrder.SIDE_CHOICES.sell:
        total_trade_value = trade_value - total_fees
    else:
        raise ValueError(f"Unknown order side '{side}'. Expected one of {MarketOrder.SIDE_CHOICES}.")

    fee_details = {
        "trade_value": utils.round_decimal(trade_value),
        "broker_commission": utils.round_decimal(broker_commission),
        "broker_commission_vat": utils.round_decimal(broker_commission_vat),
        "exchange_fees": utils.round_decimal(exchange_fees),
        "exchange_fees_vat": utils.round_decimal(exchange_fees_vat),
        "stt": utils.round_decimal(stt),
        "client_group_id": client_group_id,
        "client_group_name": ClientGroup.objects.values_list("name", flat=True).get(id=client_group_id),
        "total_fees": utils.round_decimal(total_fees),
        "total_trade_value": utils.round_decimal(total_trade_value)
    }

    return fee_details
