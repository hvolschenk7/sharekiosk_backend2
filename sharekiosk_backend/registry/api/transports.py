import logging
from datetime import datetime, timedelta
from typing import Mapping

import jwt
import pytz
import requests
from apistar.client.auth import TokenAuthentication
from apistar.client.transports import HTTPTransport
from apistar.exceptions import ErrorResponse
from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

logger = logging.getLogger(__name__)


class RegistryHTTPTransport(HTTPTransport):
    """
    The Registry-specific HTTPTransport tries to re-use a JWT token from the Django cache.

    If no token has been cached yet then it will request a new token from the Registry.
    """

    TOKEN_CACHE_PREFIX = "REGISTRY_JWT_TOKEN"

    def __init__(
        self,
        auth=None,
        decoders=None,
        encoders=None,
        headers=None,
        session=None,
        allow_cookies=True,
    ):
        if auth is None:
            token = self.get_token()
            auth = TokenAuthentication(token=token, scheme="Bearer")

        super().__init__(
            auth=auth,
            decoders=decoders,
            encoders=encoders,
            headers=headers,
            session=session,
            allow_cookies=allow_cookies,
        )

    @classmethod
    def get_token(cls, username: str = None, password: str = None) -> Mapping:
        if username is None:
            username = settings.REGISTRY_API_USERNAME

        token = cache.get(f"{cls.TOKEN_CACHE_PREFIX}:{username}")
        if token:
            logger.debug(
                f"Found authentication token for user '{username}' in the cache!"
            )
            return token

        if password is None:
            password = settings.REGISTRY_API_PASSWORD

        logger.info(f"Getting new authentication token for user {username}.")
        with requests.Session() as session:
            from sharekiosk_backend.registry.api.client import RegistryClient
            from sharekiosk_backend.core.api.client import NonValidatingClient

            client = NonValidatingClient(session=session)
            try:
                result = client.request(
                    "POST",
                    url=f"{RegistryClient.SERVER_URL}/users/auth",
                    content={"login": username, "password": password},
                    encoding="application/x-www-form-urlencoded",
                )
            except ErrorResponse as e:
                logger.error(
                    f"Error obtaining registry JWT token for user '{username}' ({e.title}).",
                    extra={
                        "title": e.title,
                        "status_code": e.status_code,
                        "content": e.content,
                    },
                )
                raise e

        if result["success"] is False:
            raise ErrorResponse(
                f"Error obtaining authorization token for user '{username}'",
                result["status"],
                result["message"],
            )

        token = result["data"]["token"]

        # Also cache the token for future use
        expiration_ts = jwt.decode(
            token, options={"verify_signature": False}, algorithms=["HS256"]
        )["exp"]
        expiration_dt = datetime.fromtimestamp(expiration_ts, tz=pytz.UTC)
        expire_at = expiration_dt - timedelta(
            minutes=5
        )  # Add five-minute margin of safety
        timeout = (expire_at - timezone.now()).total_seconds()

        cache.set(f"{cls.TOKEN_CACHE_PREFIX}:{username}", token, timeout=timeout)

        return token

    def send(self, method, url, query_params=None, content=None, encoding=None):
        """
        Set the encoding if None is provided.
        """

        if encoding is None:
            encoding = "application/json"

        return super().send(
            method, url, query_params=query_params, content=content, encoding=encoding
        )
