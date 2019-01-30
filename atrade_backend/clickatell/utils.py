import coreapi

from atrade_backend.clickatell.api import transports
from atrade_backend.clickatell.api.documents import ClickatellDocument
from atrade_backend.clickatell.exceptions import MessageSendException
from atrade_backend.comments.models import WorkflowComment


def send_text_message(client, message):

    number = client.juristic_person.contact.cell_phone.as_international
    api_client = coreapi.Client(transports=[transports.ClickatellHTTPTransport()])

    data = api_client.action(
        ClickatellDocument(),
        ["messages"],
        params={
            "content": message,
            "to": [f"{number}"],
        },
    )

    if data["messages"][0]["accepted"] is False or data["errorCode"] is not None:
        raise MessageSendException(
            number,
            data['errorCode'],
            data['error'],
            data['errorDescription']
        )

    # Always log SMS sending activity
    WorkflowComment.log_workflow_comment(client.user, client, f"Sent text message to {number}: {message}")

    return data
