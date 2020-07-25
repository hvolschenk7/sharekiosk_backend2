import logging
import os

import dramatiq
import requests
from django.conf import settings

from sharekiosk_backend.clickatell.api.client import ClickatellClient
from sharekiosk_backend.clickatell.exceptions import MessageSendException
from sharekiosk_backend.clients.models import Client
from sharekiosk_backend.comments.models import WorkflowComment


logger = logging.getLogger(__name__)

TEXT_SEND_TIMEOUT = 30_000  # 30 seconds


# Give up after 63.75 minutes. Timeout after 30 seconds.
@dramatiq.actor(max_retries=8, time_limit=TEXT_SEND_TIMEOUT)
def send_text_message(client_id, message):

    if not settings.CLICKATELL_API_KEY:
        logger.warning(
            "CLICKATELL_API_KEY not configured - skipping text message sending..."
        )
        return {}

    client = Client.objects.select_related().get(id=client_id)
    number = client.juristic_person.contact.cell_phone.as_international

    # TODO: Remove this pre go-live filter
    allowed_numbers = [
        "+27 83 447 7899",  # John
        "+27 76 106 2205",  # Kyle
        "+27 82 579 1209",  # Vanessa
        "+‭27 73 478 2345‬",  # Jason
    ]

    is_test = os.environ.get("DJANGO_SETTINGS_MODULE") == "config.settings.test"
    if not is_test and number not in allowed_numbers:
        logger.warning(f"Pre go-live: ignoring text message to {number}.")
        return {
            "messages": [],
            "errorCode": None,
            "error": None,
            "errorDescription": None,
        }

    with requests.Session() as session:
        api_client = ClickatellClient(session=session)

        data = api_client.request(
            "POST", "messages", content={"content": message, "to": [f"{number}"]}
        )

    try:
        message_errors = data["messages"][0]
    except IndexError:
        message_errors = {}

    if (
        data.get("errorCode", None) is not None
        or message_errors.get("accepted", False) is False
    ):
        raise MessageSendException(
            number,
            data.get("errorCode", message_errors.get("errorCode", None)),
            data.get("error", message_errors.get("error", None)),
            data.get("errorDescription", message_errors.get("errorDescription", None)),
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
