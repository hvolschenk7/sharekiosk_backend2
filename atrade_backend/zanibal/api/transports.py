from coreapi.transports import HTTPTransport
from coreapi import exceptions
from coreapi.document import Error


class ZanibalHTTPTransport(HTTPTransport):
    """
    The Zanibal REST API does not appear to set HTTP error codes properly. This HTTP transport
    implementation checks for the 'success' field and raises coreapi exceptions as necessary.
    """

    def transition(
        self, link, decoders, params=None, link_ancestors=None, force_codec=False
    ):
        result = super(ZanibalHTTPTransport, self).transition(
            link,
            decoders,
            params=params,
            link_ancestors=link_ancestors,
            force_codec=force_codec,
        )

        if "success" in result and result["success"] is False:
            error = Error(
                title=f"REST API call failed: {link.url}", content={"result": result}
            )

            raise exceptions.ErrorMessage(error)
        return result
