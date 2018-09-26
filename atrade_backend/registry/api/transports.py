from coreapi.transports import HTTPTransport


class RegistryHTTPTransport(HTTPTransport):

    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
