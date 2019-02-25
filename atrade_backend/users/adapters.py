from typing import Any

from allauth.account.adapter import DefaultAccountAdapter
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from django.conf import settings
from django.core.validators import EMPTY_VALUES
from django.db import connection
from django.http import HttpRequest


class AccountAdapter(DefaultAccountAdapter):
    """
    Extends the default adapter by making it compatible with django-tenants. Also allows different email confirmation
    links to be configured for different broker front-ends.
    """

    def is_open_for_signup(self, request: HttpRequest):
        return getattr(settings, "ACCOUNT_ALLOW_REGISTRATION", True)

    def render_mail(self, template_prefix, email, context):
        # Inject current 'broker' in the context so that it is accessible in the template.
        context["broker"] = connection.tenant

        return super().render_mail(template_prefix, email, context)

    def get_email_confirmation_url(self, request, emailconfirmation):
        if emailconfirmation.email_address.user.clients.exists():
            # This is a broker client user - generate URL for a specific client front-end

            try:
                if connection.tenant.email_confirmation_url not in EMPTY_VALUES:
                    # Use the email confirmation URL that has been configured for the current broker.
                    return f"{connection.tenant.email_confirmation_url}".replace(
                        "%s", emailconfirmation.key
                    )
            except AttributeError:
                # 'FakeTenant' object has no attribute 'email_confirmation_url'
                # Should only occur during migrations, run in the background
                # Safe to ignore as we shouldn't be sending confirmation emails during
                # migrations anyway.
                pass

        # Back-end system user or no email confirmation URL configured for this borker
        # Revert to standard django-allauth implementation.
        return super().get_email_confirmation_url(request, emailconfirmation)

    def send_confirmation_mail(self, request, emailconfirmation, signup):
        # Use's django-tenants' 'broker' instead of the standard django 'sites' model.
        activate_url = self.get_email_confirmation_url(request, emailconfirmation)
        ctx = {
            "broker": connection.tenant,
            "user": emailconfirmation.email_address.user,
            "activate_url": activate_url,
            "key": emailconfirmation.key,
        }
        if signup:
            email_template = "account/email/email_confirmation_signup"
        else:
            email_template = "account/email/email_confirmation"
        self.send_mail(email_template, emailconfirmation.email_address.email, ctx)


class SocialAccountAdapter(DefaultSocialAccountAdapter):
    def is_open_for_signup(self, request: HttpRequest, sociallogin: Any):
        return getattr(settings, "ACCOUNT_ALLOW_REGISTRATION", True)
