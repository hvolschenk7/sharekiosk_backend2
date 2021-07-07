import logging

import dramatiq

# import json
# import base64

# from django.core.mail import EmailMessage, EmailMultiAlternatives
from django.conf import settings

# from django.utils.text import slugify
from dramatiq import rate_limits
from dramatiq.rate_limits import backends

logger = logging.getLogger(__name__)

backend = backends.redis.RedisBackend(client=settings.REDIS_TASK_QUEUE)
EMAIL_THROTTLE = rate_limits.WindowRateLimiter(
    backend, "email-mutex", limit=1, window=5  # 1 email every 5 seconds
)


# Try up to 16 times up to 5 minutes apart for a total of 62.75 minutes. Timeout if not successful in 30 seconds
@dramatiq.actor(max_retries=16, max_backoff=300_000, time_limit=30_000)
def send_mail(key: str):
    """
    Based on DefaultAccountAdapter.render_email. Instantiates and sends an email message asynchronously based on the
    definition stored in Redis under the key provided.
    """
    # Only permit one email to be sent every 5 seconds - prevents flooding the email server and getting
    # 'sender thread limit exceeded' errors from SMTP server
    # TODO: Re-enable after transaction history rebuild.
    logger.warning("Email features disabled - skipping message sending...")
    return
    # with EMAIL_THROTTLE.acquire():
    #
    #     # Fetch the email definition from Redis based on the key provided
    #     email_definition = settings.REDIS_TASK_QUEUE.get(key)
    #     email_definition = json.loads(email_definition)
    #
    #     # Fetch the attachment from the email definition
    #     attachments = email_definition["attachments"]
    #
    #     if "txt" in email_definition["bodies"]:
    #         msg = EmailMultiAlternatives(
    #             email_definition["subject"],
    #             email_definition["bodies"]["txt"],
    #             email_definition["from_email"],
    #             [email_definition["email"]],
    #         )
    #         if "html" in email_definition["bodies"]:
    #             msg.attach_alternative(email_definition["bodies"]["html"], "text/html")
    #     else:
    #         msg = EmailMessage(
    #             email_definition["subject"],
    #             email_definition["bodies"]["html"],
    #             email_definition["from_email"],
    #             [email_definition["email"]],
    #         )
    #         msg.content_subtype = "html"  # Main content is now text/html
    #
    #     # Decode and attach the attachments
    #     safe_attachment_name = slugify(email_definition["subject"])
    #     for number, attachment in enumerate(attachments):
    #         msg.attach(
    #             f"{safe_attachment_name}-attachment-{number + 1}.pdf",
    #             base64.b64decode(attachment),
    #         )
    #
    #     msg.send()
