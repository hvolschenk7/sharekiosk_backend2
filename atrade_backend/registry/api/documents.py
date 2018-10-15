import coreapi
import coreschema
from django.conf import settings


class RegistryDocument(coreapi.Document):
    """ See /docs/endpoint_docs/help.html for details """

    def __init__(self):
        registry_url = f"https://{settings.REGISTRY_API_HOST}:{settings.REGISTRY_API_PORT}{settings.REGISTRY_API_ENDPOINT}"
        super().__init__(
            title="4AX registry API",
            url=f"{registry_url}/",
            content={
                "GetHoldings": coreapi.Link(
                    url=f"{registry_url}/ProvideAccountHoldings",
                    action="post",
                    fields=[
                        coreapi.Field(
                            name="ClientID",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="The client account ID number assigned by the registry.",
                        ),
                        coreapi.Field(
                            name="Account",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Account identifier issued by the registry.",
                        ),
                        coreapi.Field(
                            name="BrokerID",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Exchange-issued identifier of the brokerage firm that the account belongs "
                            "to (usually A_TRADE).",
                        ),
                        coreapi.Field(
                            name="SecurityID",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Identifier of the listed instrument to retrieve holdings for.",
                        ),
                    ],
                    description="Contains full details of registry client holdings, both cash and securities, by "
                    "client / broker (Account).",
                ),
                "GetTransactions": coreapi.Link(
                    url=f"{registry_url}/ProvideTransactions",
                    action="post",
                    fields=[
                        coreapi.Field(
                            name="ClientID",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="The client account ID number assigned by the registry.",
                        ),
                        coreapi.Field(
                            name="Account",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Account identifier issued by the registry.",
                        ),
                        coreapi.Field(
                            name="BrokerID",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Exchange-issued identifier of the brokerage firm that the account belongs "
                            "to.",
                        ),
                        coreapi.Field(
                            name="SecurityID",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Identifier of the listed instrument to retrieve holdings for.",
                        ),
                        coreapi.Field(
                            name="TransactionTypeID",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Registry code for transaction type processed.",
                        ),
                    ],
                    description="Contains full details of registry client processed transactions by "
                    "client / broker / security.",
                ),
            },
        )
