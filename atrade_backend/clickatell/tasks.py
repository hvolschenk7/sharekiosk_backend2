import logging
import os

import coreapi
import dramatiq

from atrade_backend.clickatell.api import transports
from atrade_backend.clickatell.api.documents import ClickatellDocument
from atrade_backend.clickatell.exceptions import MessageSendException
from atrade_backend.clients.models import Client
from atrade_backend.comments.models import WorkflowComment


logger = logging.getLogger(__name__)


@dramatiq.actor(max_retries=5, time_limit=10_000)
def send_text_message(client_id, message):
    if os.getenv("DJANGO_SETTINGS_MODULE") == "config.settings.production":
        # TEMPORARY: Do not send SMS messages prior to official go-live.
        # See: https://github.com/pallidus-fintech/atrade_backend/issues/62
        logger.warning(f"Blocking pre-cutover message on production: {message}.")
        return {
            "messages": [],
            "errorCode": None,
            "error": None,
            "errorDescription": None,
        }

    client = Client.objects.select_related().get(id=client_id)
    number = client.juristic_person.contact.cell_phone.as_international
    api_client = coreapi.Client(transports=[transports.ClickatellHTTPTransport()])

    data = api_client.action(
        ClickatellDocument(),
        ["messages"],
        params={"content": message, "to": [f"{number}"]},
    )

    if data["messages"][0]["accepted"] is False or data["errorCode"] is not None:
        raise MessageSendException(
            number, data["errorCode"], data["error"], data["errorDescription"]
        )

    # Hide password details
    if "Your initial password is:" in message:
        message = message.rsplit(":", maxsplit=1)[0]
        message += ": <hidden>"

    # Always log SMS sending activity
    WorkflowComment.log_workflow_comment(
        client.user, client, f"Sent text message to {number}: {message}"
    )

    return data
