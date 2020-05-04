import logging
import urllib
from typing import Dict

from apistar.client import transports

logger = logging.getLogger(__name__)


class NonValidatingClient:
    """
    A simple client that does not parse or validate any Swagger / OpenAPI schemas.

    It re-uses a handful of features from API Star, and is hopefully only slightly more useful than having
    to construct the requests manually.
    """

    SERVER_URL = None

    def __init__(
        self,
        auth=None,
        decoders=None,
        encoders=None,
        headers=None,
        session=None,
        allow_cookies=True,
    ):
        # Retain the parameters that we will need for lazy initialization of the transport in async-safe
        # versions of the Client later on.
        self.auth = auth
        self.decoders = decoders
        self.encoders = encoders
        self.headers = headers
        self.session = session
        self.allow_cookies = allow_cookies

        self.transport = None

    def init_transport(
        self,
        auth=None,
        decoders=None,
        encoders=None,
        headers=None,
        session=None,
        allow_cookies=True,
    ):
        return transports.HTTPTransport(
            auth=auth,
            decoders=decoders,
            encoders=encoders,
            headers=headers,
            session=session,
            allow_cookies=allow_cookies,
        )

    def _get_url(self, url: str):
        parsed_url = urllib.parse.urlparse(url)
        if parsed_url.hostname is None:
            return urllib.parse.urljoin(self.SERVER_URL, url)

        return url

    def request(
        self,
        method: str,
        url: str,
        content: Dict = None,
        encoding: str = None,
        **params,
    ):
        if self.transport is None:
            # Lazy initialization of the transport, so that we can support async requests in async-based
            # subclasses.
            self.transport = self.init_transport(
                self.auth,
                self.decoders,
                self.encoders,
                self.headers,
                self.session,
                self.allow_cookies,
            )

        return self.transport.send(
            method,
            self._get_url(url),
            query_params=params,
            content=content,
            encoding=encoding,
        )
