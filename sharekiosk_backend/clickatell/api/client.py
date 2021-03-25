import logging

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ImproperlyConfigured

from sharekiosk_backend.clickatell.api.transports import ClickatellHTTPTransport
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

        config_setting = settings.CLICKATELL_WHITELIST
        if config_setting == "staff":
            self._whitelist_enabled = True
        elif config_setting == "all":
            self._whitelist_enabled = False
        else:
            raise ImproperlyConfigured(
                f"Unknown value '{config_setting}' configured for CLICKATELL_WHITELIST."
            )

        if self._whitelist_enabled:
            user_model = get_user_model()
            email_field_name = user_model.get_email_field_name()

            self._whitelist = set(
                get_user_model()
                .objects.values_list(email_field_name, flat=True)
                .filter(is_staff=True)
            )
        else:
            self._whitelist = set()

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
