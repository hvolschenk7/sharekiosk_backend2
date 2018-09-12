from django import template

from ...clients.models import Client

register = template.Library()


@register.simple_tag
def not_fica_compliant_count():
    return Client.objects.not_fica_compliant().count()
