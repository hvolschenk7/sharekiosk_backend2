from urllib.parse import urlparse

from django import template
from django.conf import settings

register = template.Library()


@register.filter(name="friendly_domain")
def friendly_domain(value):
    """
    Generate user-friendly representation of a URL (without scheme and path info)

    :param value: A URL (e.g. http://atrade.co.za)
    :return: The hostname of the URL (e.g. atrade.co.za)
    """
    domain = urlparse(value)
    return domain.hostname


@register.simple_tag
def static_url_prefix():
    """
    Accessor for STATIC_URL_PREFIX configuration setting.

    :return: The value that has been configured for STATIC_URL_PREFIX
    """
    return settings.STATIC_URL_PREFIX
