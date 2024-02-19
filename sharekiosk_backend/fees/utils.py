from django.db.models import Q, Min
from django.utils import timezone
from decimal import Decimal

from sharekiosk_backend.core import utils
from sharekiosk_backend.market.models import FIXOrderBase


def calc_fee_estimate(quantity, price, side, client_group_id, security):
    """
    Provide an estimate of the fees that would apply for the given input parameters

    :return: A dictionary containing the detailed fee breakdown.
    """
    from sharekiosk_backend.fees.models import (
        BrokerCommission,
        STT,
        VAT,
        ExchangeFee,
        IPL,
        StrateAdVelorumFee,
    )
    from sharekiosk_backend.clients.models import ClientGroup, MarketOrder
    from sharekiosk_backend.market.models import Security

    side = str(side)

    trade_value = utils.round_decimal(Decimal(quantity) * Decimal(price))

    broker_commission = utils.round_decimal(
        BrokerCommission.objects.calc_commission(trade_value, client_group_id)
    )
    restricted = Security.objects.values_list("restricted", flat=True).get(id=security)

    exchange_fees = utils.round_decimal(ExchangeFee.objects.calc_fee(trade_value, restricted))

    stt = (
        utils.round_decimal(STT.objects.calc_stt(trade_value))
        if side == FIXOrderBase.SIDE_CHOICES.buy
        else Decimal(0.00)
    )

    ipl = utils.round_decimal(IPL.objects.calc_ipl(trade_value))
    strate_fee = utils.round_decimal(StrateAdVelorumFee.objects.calc_strate(trade_value))

    total_fees = broker_commission + exchange_fees + ipl + strate_fee
    total_vat = utils.round_decimal(VAT.objects.calc_vat(total_fees))


    if side == MarketOrder.SIDE_CHOICES.buy:
        total_trade_value = trade_value + total_fees + total_vat + stt
    elif side == MarketOrder.SIDE_CHOICES.sell:
        total_trade_value = trade_value - total_fees - total_vat - stt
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
        "strate": strate_fee,
        "client_group_id": client_group_id,
        "client_group_name": ClientGroup.objects.values_list("name", flat=True).get(
            id=client_group_id
        ),
        "total_fees": total_fees,
        "total_vat": total_vat,
        "total_trade_value": total_trade_value,
    }

    return fee_details


def calculate_withdrawal_fee(amount):
    """
    Provide an estimate of the withdrawal fees that applies for the given amount

    :return: A dictionary containing the detailed fee breakdown.
    """
    from sharekiosk_backend.fees.models import (
        VAT,
        WithdrawalFee,
    )
    withdrawal_fee_amount = utils.round_decimal(WithdrawalFee.objects.calc_withdrawal_fee(amount))
    vat_amount = utils.round_decimal(VAT.objects.calc_vat(withdrawal_fee_amount))
    total_withdrawal_charges = vat_amount + withdrawal_fee_amount

    net_amount = Decimal(amount) - Decimal(total_withdrawal_charges) if total_withdrawal_charges < amount else \
        Decimal(amount)

    withdrawal_fee_details = {
        "requested_amount": amount,
        "vat_amount": vat_amount,
        "withdrawal_fee_amount": withdrawal_fee_amount,
        "total_withdrawal_charges": total_withdrawal_charges,
        "net_amount": net_amount
    }
    return withdrawal_fee_details


def return_minimum_withdrawable_amount():
    """
    Parameters : None
    Returns : the minimum withdrawable amount.
    -------

    """
    from sharekiosk_backend.fees.models import (
        VAT,
        WithdrawalFee
    )
    today = timezone.now().date()
    min_withdrawable_fee_value = WithdrawalFee.objects.filter(
        (Q(start=None) | Q(start__lte=today))
        & (Q(end=None) | Q(end__gte=today))
    ).values_list("constant_fee", flat=True).aggregate(min_value=Min("constant_fee"))['min_value']
    vat_amount = utils.round_decimal(VAT.objects.calc_vat(min_withdrawable_fee_value))
    min_withdrawal_fee_amount = min_withdrawable_fee_value + vat_amount
    return min_withdrawal_fee_amount
