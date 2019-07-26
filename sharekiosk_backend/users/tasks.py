import collections
import logging

import dramatiq
from django.core.mail import EmailMessage, EmailMultiAlternatives

logger = logging.getLogger(__name__)


@dramatiq.actor(max_retries=8, time_limit=30_000)
def send_mail(email_definition: collections.Mapping):
    """
    Based on DefaultAccountAdapter.render_email. Instantiates and sends an email message asynchronously based on the
    definition provided.
    """
    if "txt" in email_definition["bodies"]:
        msg = EmailMultiAlternatives(
            email_definition["subject"],
            email_definition["bodies"]["txt"],
            email_definition["from_email"],
            [email_definition["email"]],
        )
        if "html" in email_definition["bodies"]:
            msg.attach_alternative(email_definition["bodies"]["html"], "text/html")
    else:
        msg = EmailMessage(
            email_definition["subject"],
            email_definition["bodies"]["html"],
            email_definition["from_email"],
            [email_definition["email"]],
        )
        msg.content_subtype = "html"  # Main content is now text/html

    msg.send()
