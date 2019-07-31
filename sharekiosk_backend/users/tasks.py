import collections
import logging

import redis
import dramatiq
import json
import base64

from django.core.mail import EmailMessage, EmailMultiAlternatives
from django.conf import settings

logger = logging.getLogger(__name__)


@dramatiq.actor(max_retries=8, time_limit=30_000)
def send_mail(key: str):
    """
    Based on DefaultAccountAdapter.render_email. Instantiates and sends an email message asynchronously based on the
    definition stored in Redis under the key provided.
    """

    redis_ = redis.Redis.from_url(settings.REDIS_QUEUE_URL)

    # Fetch the email definition from Redis based on the key provided
    email_definition = redis_.get(key)
    email_definition = json.loads(email_definition)

    # Fetch the attachment from the email definition
    attachment = email_definition['attachment']
    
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
    
    if attachment is not None:
        # Decode and attach the attachment
        msg.attach('contract-note.pdf', base64.b64decode(attachment))

    msg.send()
