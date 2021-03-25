import logging
from typing import Dict, MutableSet

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from sharekiosk_backend.clickatell.api.transports import ClickatellHTTPTransport
from sharekiosk_backend.clients.models import Contact
from sharekiosk_backend.core.api.client import NonValidatingClient


logger = logging.getLogger(__name__)


class ClickatellClient(NonValidatingClient):
    """
    Client for making calls to the Clickatell API endpoints
    """

    SERVER_URL = f"{settings.CLICKATELL_API_ENDPOINT}/"

    def __init__(
        self,
        auth=None,
        decoders=None,
        encoders=None,
        headers=None,
        session=None,
        allow_cookies=True,
    ):
        super().__init__(
            auth=auth,
            decoders=decoders,
            encoders=encoders,
            headers=headers,
            session=session,
            allow_cookies=allow_cookies,
        )

        config_setting = settings.CLICKATELL_ALLOWLIST
        if config_setting == "staff":
            self._staff_filter_enabled = True
        elif config_setting == "all":
            self._staff_filter_enabled = False
        else:
            raise ImproperlyConfigured(
                f"Unknown value '{config_setting}' configured for CLICKATELL_ALLOWLIST."
            )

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

    def request(
        self,
        method: str,
        url: str,
        content: Dict = None,
        encoding: str = None,
        **params,
    ):
        if self._staff_filter_enabled:
            if method.lower() == "post" and url == "messages":
                content["to"] = list(set(content["to"]) & self._get_allowlist())

        return super().request(
            method, url, content=content, encoding=encoding, **params
        )

    def _get_allowlist(self) -> MutableSet[str]:
        if self._staff_filter_enabled:
            return set(
                Contact.objects.values_list(
                    "cell_phone", flat=True
                ).get_is_staff_user_contacts(is_staff=True)
            )

        return set()
