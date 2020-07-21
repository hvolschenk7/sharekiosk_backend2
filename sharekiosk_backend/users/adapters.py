import logging
import os
from typing import Any

import json
import base64
import uuid

from allauth.account.adapter import DefaultAccountAdapter
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from django.conf import settings
from django.core.validators import EMPTY_VALUES
from django.db import connection
from django.http import HttpRequest
from django.template import TemplateDoesNotExist
from django.template.loader import render_to_string

from sharekiosk_backend.clients.models import Client
from sharekiosk_backend.users import tasks as user_tasks


logger = logging.getLogger(__name__)


class AccountAdapter(DefaultAccountAdapter):
    """
    Extends the default adapter by making it compatible with django-tenants. Also allows different email confirmation
    links to be configured for different broker front-ends.
    """

    def is_open_for_signup(self, request: HttpRequest):
        return getattr(settings, "ACCOUNT_ALLOW_REGISTRATION", True)

    def render_mail(self, template_prefix, email, context):
        """
        Split email rendering and message creation so that emails can be sent asynchronously via Dramatiq.

        :return: A dictionary containing the email definition, which can be used to create a new email message. The
        dictionary is JSON serializable, which means that it can be passed to a Dramaatiq task for further processing.
        """
        subject = render_to_string("{}_subject.txt".format(template_prefix), context)
        # Remove superfluous line breaks
        subject = " ".join(subject.splitlines()).strip()
        subject = self.format_email_subject(subject)

        from_email = self.get_from_email()

        bodies = {}
        for ext in ["html", "txt"]:
            try:
                template_name = "{}_message.{}".format(template_prefix, ext)
                bodies[ext] = render_to_string(template_name, context).strip()
            except TemplateDoesNotExist:
                if ext == "txt" and not bodies:
                    # We need at least one body
                    raise

        return {
            "subject": subject,
            "bodies": bodies,
            "from_email": from_email,
            "email": email,
        }

    def get_email_confirmation_url(self, request, emailconfirmation):
        user_id = emailconfirmation.email_address.user_id
        if Client.objects.filter(user_id=user_id).exists():
            # This is a broker client user - generate URL for a specific client front-end

            if connection.tenant.email_confirmation_url not in EMPTY_VALUES:
                # Use the email confirmation URL that has been configured for the current broker.
                return f"{connection.tenant.email_confirmation_url}".replace(
                    "%s", emailconfirmation.key
                )

        # Back-end system user or no email confirmation URL configured for this broker
        # Revert to standard django-allauth implementation.
        return super().get_email_confirmation_url(request, emailconfirmation)

    def send_confirmation_mail(self, request, emailconfirmation, signup):
        # Use's django-tenants' 'broker' instead of the standard django 'sites' model.
        activate_url = self.get_email_confirmation_url(request, emailconfirmation)

        try:
            client = Client.objects.get(user_id=emailconfirmation.email_address.user_id)
        except Client.DoesNotExist:
            client = None

        ctx = {
            "broker": connection.tenant,
            "client": client,
            "user": emailconfirmation.email_address.user,
            "activate_url": activate_url,
            "key": emailconfirmation.key,
        }
        if signup:
            email_template = "account/email/email_confirmation_signup"
        else:
            email_template = "account/email/email_confirmation"

        self.send_mail(email_template, emailconfirmation.email_address.email, ctx)

    def send_mail(self, template_prefix, email, context, attachments=[]):
        """
        Pass the email definition to a Dramatiq task for asynchronous sending.
        """
        # TODO: Remove this pre go-live filter
        allowed_emails = [
            "general@atrade.co.za",  # System admin
            "john.cass77@gmail.com",  # John
            "kyle@atrade.co.za",  # Kyle
            "vanessa@atrade.co.za",  # Vanessa
            "jason@verbatic.io‬",  # Jason
        ]

        is_test = os.environ.get("DJANGO_SETTINGS_MODULE") == "config.settings.test"
        if not is_test and email not in allowed_emails:
            logger.warning(f"Pre go-live: ignoring email message to {email}.")
            return

        email_definition = self.render_mail(template_prefix, email, context)

        # Base64 encode the attachments and add it to the email definition
        email_definition["attachments"] = list(
            map(lambda a: base64.b64encode(a).decode(), attachments)
        )
        id_ = uuid.uuid4()
        # Save to redis
        key = f"sharekiosk-email:{template_prefix}:{email}:{id_}"
        settings.REDIS_TASK_QUEUE.set(key, json.dumps(email_definition))

        # Queue task
        user_tasks.send_mail.send_with_options(args=(key,))


class SocialAccountAdapter(DefaultSocialAccountAdapter):
    def is_open_for_signup(self, request: HttpRequest, sociallogin: Any):
        return getattr(settings, "ACCOUNT_ALLOW_REGISTRATION", True)
