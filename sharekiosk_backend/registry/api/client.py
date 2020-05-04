import logging

from django.conf import settings

from sharekiosk_backend.core.api.client import NonValidatingClient
from sharekiosk_backend.registry.api.transports import RegistryHTTPTransport


logger = logging.getLogger(__name__)


class RegistryClient(NonValidatingClient):
    """
    Client for making calls to the registry's API endpoints
    """

    # TODO: Switch to HTTPS once 4AX applications have been migrated to new servers
    SERVER_URL = f"http://{settings.REGISTRY_API_HOST}:{settings.REGISTRY_API_PORT}"
    f"{settings.REGISTRY_API_ENDPOINT}"

    def init_transport(
        self,
        auth=None,
        decoders=None,
        encoders=None,
        headers=None,
        session=None,
        allow_cookies=True,
    ):

        return RegistryHTTPTransport(
            auth=auth,
            decoders=decoders,
            encoders=encoders,
            headers=headers,
            session=session,
            allow_cookies=allow_cookies,
        )
