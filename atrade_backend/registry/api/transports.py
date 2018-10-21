import coreapi
from coreapi.transports import HTTPTransport
from django.conf import settings


class RegistryHTTPTransport(HTTPTransport):

    headers = {"Content-Type": "application/json", "Accept": "application/json"}

    def __init__(
        self,
        credentials=None,
        headers=None,
        auth=None,
        session=None,
        request_callback=None,
        response_callback=None,
    ):
        if auth is None:
            auth = coreapi.auth.BasicAuthentication(
                username=settings.REGISTRY_API_USERNAME,
                password=settings.REGISTRY_API_PASSWORD,
            )

        super().__init__(
            credentials=credentials,
            headers=headers,
            auth=auth,
            session=session,
            request_callback=request_callback,
            response_callback=response_callback,
        )

        # TODO: Enable SSL certificate check on production?
        self._session.verify = False
