from django import template

from ...clients.models import Client, CashInstruction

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
