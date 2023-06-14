from django import template

from ...clients.models import Client, CashInstruction, MarketOrder
from ...users.models import User

register = template.Library()


@register.simple_tag
def not_fica_compliant_count():
    return Client.objects.not_fica_compliant().count()


@register.simple_tag
def new_instruction_count():
    return CashInstruction.objects.new().count()


@register.simple_tag
def processing_instruction_count():
    return CashInstruction.objects.in_processing().count()


@register.simple_tag
def booked_orders_count():
    return MarketOrder.objects.booked().count()


@register.simple_tag
def processing_orders_count():
    return MarketOrder.objects.in_processing().count()


@register.simple_tag
def failed_orders_count():
    return MarketOrder.objects.failed().count()


@register.filter
def has_permission(user, permission):
    return user.has_perm(permission)
