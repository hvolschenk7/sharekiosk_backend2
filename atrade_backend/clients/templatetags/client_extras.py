from django import template

from ...clients.models import Client, CashInstruction, MarketOrder

register = template.Library()


@register.simple_tag
def not_fica_compliant_count():
    return Client.objects.not_fica_compliant().count()


@register.simple_tag
def new_instruction_count():
    return CashInstruction.objects.new().count()


@register.simple_tag
def processing_cash_instruction_count():
    return CashInstruction.objects.in_processing().count()


@register.simple_tag
def booked_market_orders_count():
    return MarketOrder.objects.booked().count()


@register.simple_tag
def processing_market_orders_count():
    return MarketOrder.objects.in_processing().count()
