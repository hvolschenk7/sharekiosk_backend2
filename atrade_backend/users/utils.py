from allauth.account import app_settings
from allauth.account.models import EmailAddress
from allauth.account.utils import user_email
from rest_framework.exceptions import ValidationError
from django.contrib.auth import login as django_login
from django.utils.translation import ugettext_lazy as _


def create_token(token_model, user):
    token, _ = token_model.objects.get_or_create(user=user)

    return token


def do_login(request, token_model, user):
    """
    Perform login and generate a new token for the user.

    :param request: the current request object of the view that the login is being performed in.
    :param token_model: Model to use for generating the token.
    :param user: The user to be logged in.
    :return: The newly generated token for this user.
    """
    django_login(request, user, backend="allauth.account.auth_backends.AuthenticationBackend")
    return create_token(token_model, user)


def sync_user_email_address_primary(user):
    """
    Based on django-allauth's 'sync_user_email_address' with the addition of ensuring that there is always at least
    one primary email address for a user.
    """
    from .models import EmailAddress
    email = user_email(user)

    if email:
        email_address = EmailAddress.objects.filter(user=user, email__iexact=email)

        if not email_address.exists():
            if app_settings.UNIQUE_EMAIL \
                    and EmailAddress.objects.filter(email__iexact=email).exists():
                # Email already exists for another user - bail out
                return

            EmailAddress.objects.create(user=user,
                                        email=email,
                                        primary=True,
                                        verified=False)
        else:
            email_address = email_address.first()
            if email_address.primary is False:
                email_address.primary = True
                email_address.save()
            else:
                # Already primary - ignore
                return


def check_email_verification_status(user):
    """
    Check if the user has a primary email address, and that it has been verified.

    :param user: The user to check the email address for.
    :raises: Validation error if no primary email is found, or it has not been verified.
    """
    from allauth.account import app_settings

    if (
        app_settings.EMAIL_VERIFICATION
        == app_settings.EmailVerificationMethod.MANDATORY
    ):
        email_address = EmailAddress.objects.get_primary(user)

        if email_address is None:
            raise ValidationError(
                _("No email address on record for this user."),
                code="no_registered_email",
            )
        elif not email_address.verified:
            raise ValidationError(
                _(
                    f"Email address {email_address.email} has not been verified. "
                    f"Please check your inbox for the confirmation link."
                ),
                code="email_not_verified",
            )
