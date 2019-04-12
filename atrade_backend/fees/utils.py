from decimal import Decimal

from atrade_backend.core import utils
from atrade_backend.market.models import FIXOrderMixin


def calc_fee_estimate(quantity, price, side, client_group_id):
    from atrade_backend.fees.models import BrokerCommission, STT, VAT, ExchangeFee

    trade_value = Decimal(quantity) * Decimal(price)
    broker_commission = BrokerCommission.objects.calc_commission(
        trade_value, client_group_id
    )
    broker_commission += VAT.objects.calc_vat(broker_commission)

    exchange_fees = ExchangeFee.objects.calc_fee(trade_value)
    exchange_fees += VAT.objects.calc_vat(exchange_fees)

    stt = (
        STT.objects.calc_stt(trade_value)
        if side == FIXOrderMixin.SIDE_CHOICES.buy
        else 0
    )

    total = trade_value + broker_commission + exchange_fees + stt
    return utils.round_decimal(total)
