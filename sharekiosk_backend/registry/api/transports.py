import logging
from typing import Mapping

import coreapi
from coreapi import Error
from coreapi.exceptions import ErrorMessage
from coreapi.transports import HTTPTransport
from django.conf import settings

from sharekiosk_backend.registry.api.documents import RegistryDocument

logger = logging.getLogger(__name__)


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
            # Not providing a token slows things down - issue warning
            logger.warning(
                "No authentication token provided for registry API call. Doing additional request to obtain "
                "token now..."
            )

            result = self.get_token()
            if isinstance(result, Error):
                raise ErrorMessage(result)

            token = result["data"]["token"]
            auth = coreapi.auth.TokenAuthentication(token=token, scheme="Bearer")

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

    def transition(
        self, link, decoders, params=None, link_ancestors=None, force_codec=False
    ):
        result = super().transition(
            link,
            decoders,
            params=params,
            link_ancestors=link_ancestors,
            force_codec=force_codec,
        )

        if result["success"] is False:
            error = Error(
                title=f"Error calling API {link}.",
                content={"message": f"{result['status']} - {result['message']}."},
            )

            raise ErrorMessage(error)

        return result["data"]

    @classmethod
    def get_token(cls, username: str = None, password: str = None) -> Mapping:

        if username is None:
            username = settings.REGISTRY_API_USERNAME

        if password is None:
            password = settings.REGISTRY_API_PASSWORD

        api_client = coreapi.Client()
        document = RegistryDocument()

        logger.info(f"Getting new authentication token for user {username}.")
        response = api_client.action(
            document,
            ["GetAuthorization"],
            params={"login": username, "password": password},
        )

        if response["success"] is False:
            error = Error(
                title=f"Error obtaining authorization token for user {username}.",
                content={"message": f"{response['status']} - {response['message']}."},
            )

            raise ErrorMessage(error)

        return response
