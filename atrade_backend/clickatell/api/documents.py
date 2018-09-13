import coreapi
import coreschema
from django.conf import settings


class ClickatellDocument(coreapi.Document):
    """ See https://www.clickatell.com/developers/api-documentation/rest-api-request-parameters/ """
    def __init__(self):
        super().__init__(
            title="Clickatell SMS API",
            url=f"{settings.CLICKATELL_API_ENDPOINT}/",
            content={
                "count": coreapi.Link(
                    url=f"{settings.CLICKATELL_API_ENDPOINT}/public-client/messages/count",
                    action="get",
                    fields=[
                        coreapi.Field(
                            name="from",
                            required=True,
                            location="query",
                            schema=coreschema.String(),
                            description="From date in format MM-DD-YYYY.",
                        ),
                        coreapi.Field(
                            name="to",
                            required=True,
                            location="query",
                            schema=coreschema.String(),
                            description="To date in format MM-DD-YYYY.",
                        ),
                    ],
                    description="Returns the number of messages sent by the account for the given date range.",
                ),
                "count_replies": coreapi.Link(
                    url=f"{settings.CLICKATELL_API_ENDPOINT}/public-client/reply-messages/count",
                    action="get",
                    fields=[
                        coreapi.Field(
                            name="from",
                            location="query",
                            schema=coreschema.String(),
                            description="From date in format MM-DD-YYYY.",
                        ),
                        coreapi.Field(
                            name="to",
                            location="query",
                            schema=coreschema.String(),
                            description="To date in format MM-DD-YYYY.",
                        ),
                    ],
                    description="Returns the number of messages received by the account for the given date range.",
                ),
                "balance": coreapi.Link(
                    url=f"{settings.CLICKATELL_API_ENDPOINT}/public-client/balance",
                    action="get",
                    description="This will return the balance for the account associated with the given API-key.",
                ),
                "status": coreapi.Link(
                    url=f"{settings.CLICKATELL_API_ENDPOINT}/public-client/message/status",
                    action="get",
                    description="This API method will return the status of the given message ID.",
                ),
                "messages": coreapi.Link(
                    url=f"{settings.CLICKATELL_API_ENDPOINT}/messages/",
                    action="post",
                    fields=[
                        coreapi.Field(
                            name="content",
                            required=True,
                            location="form",
                            schema=coreschema.String(),
                            description="Content of the message.",
                        ),
                        coreapi.Field(
                            name="to",
                            required=True,
                            location="form",
                            schema=coreschema.Array(
                                description="Number to deliver the message to (number must start with '+'.)"
                            ),
                            description="Phone number.",
                        ),
                        coreapi.Field(
                            name="from",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="The two-way number that will be used for message delivery.",
                        ),
                        coreapi.Field(
                            name="content",
                            required=False,
                            location="form",
                            # schema=coreschema.(),
                            description="Message body (content) delivered by client needs to be in binary format.",
                        ),
                        coreapi.Field(
                            name="clientMessageId",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Value received from client system.",
                        ),
                        # Example:
                        #   2017-02-27T14:30:00+0200
                        coreapi.Field(
                            name="scheduledDeliveryTime",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Schedule your message to be delivered at a specified time. "
                                        "Format: yyyy-MM-ddTHH:mm:ss+0200 (with +0200 representing the time zone)",
                        ),
                        coreapi.Field(
                            name="userDataHeader",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="UDH (user data header) content of a message.",
                        ),
                        coreapi.Field(
                            name="validityPeriod",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="Our system will attempt to resubmit unsuccessful messages for the duration "
                                        "of the validity period. The request will be cancelled if it has not been "
                                        "successfully processed once the validity period is exceeded. The "
                                        "default period is 1440 minutes (1 day).",
                        ),
                        coreapi.Field(
                            name="charset",
                            required=False,
                            location="form",
                            schema=coreschema.String(),
                            description="ASCII, UCS2-BE, UTF-8, Windows-1252. If you do not specify the charset, "
                                        "it will be treated as UTF-8 by default.",
                        ),
                    ],
                    description="SMS messages are sent by making HTTP or HTTPS calls to the API. You can loop "
                                "through your list of mobile numbers and make HTTPS requests to send SMS messages "
                                "to them.",
                )
            })
