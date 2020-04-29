from apistar.client.transports import HTTPTransport
from django.conf import settings


class ClickatellHTTPTransport(HTTPTransport):
    def send(self, method, url, query_params=None, content=None, encoding=None):
        """
        Inject Clickatell API key header info into each request.
        """

        if encoding is None:
            encoding = "application/x-www-form-urlencoded"

        self.headers["Authorization"] = settings.CLICKATELL_API_KEY
        self.headers["Accept"] = "application/json"

        return super().send(
            method, url, query_params=query_params, content=content, encoding=encoding
        )
