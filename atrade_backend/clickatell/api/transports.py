from coreapi.transports import HTTPTransport
from django.conf import settings


class ClickatellHTTPTransport(HTTPTransport):

    headers = {
        "Authorization": settings.CLICKATELL_API_KEY,
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
