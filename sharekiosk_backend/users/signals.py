from allauth.account.signals import user_logged_out, user_logged_in
from django.contrib.auth import user_logged_in as django_user_logged_in
from django.contrib.auth import user_logged_out as django_user_logged_out
from django.dispatch import receiver
from rest_framework.authtoken.models import Token
from sundial.utils import set_session_timezone

from sharekiosk_backend.users import utils


@receiver(user_logged_in)
def assign_user_timezone(request, user, **kwargs):
    set_session_timezone(request.session, user.timezone)


@receiver(user_logged_in)
@receiver(django_user_logged_in)
def create_token(request, user, **kwargs):
    utils.create_token(Token, user)


@receiver(user_logged_out)
@receiver(django_user_logged_out)
def delete_token(request, user, **kwargs):
    if user is not None:  # API users
        try:
            user.auth_token.delete()
        except (Token.DoesNotExist, AssertionError):
            pass
