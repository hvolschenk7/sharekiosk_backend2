from django.contrib.auth import user_logged_in
from django.dispatch import receiver
from sundial.utils import set_session_timezone


@receiver(user_logged_in)
def assign_user_timezone(request, user, **kwargs):
    set_session_timezone(request.session, user.timezone)
