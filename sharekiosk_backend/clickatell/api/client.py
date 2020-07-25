import logging

from django.conf import settings

from sharekiosk_backend.clickatell.api.transports import ClickatellHTTPTransport
from sharekiosk_backend.core.api.client import NonValidatingClient


logger = logging.getLogger(__name__)


class ClickatellClient(NonValidatingClient):
    """
    Client for making calls to the Clickatell API endpoints
    """

    SERVER_URL = f"{settings.CLICKATELL_API_ENDPOINT}/"

    def init_transport(
        self,
        auth=None,
        decoders=None,
        encoders=None,
        headers=None,
        session=None,
        allow_cookies=True,
    ):
        return ClickatellHTTPTransport(
            auth=auth,
            decoders=decoders,
            encoders=encoders,
            headers=headers,
            session=session,
            allow_cookies=allow_cookies,
        )
