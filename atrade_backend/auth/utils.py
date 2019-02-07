from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group

REGISTRATION_ADMIN_GROUP = "Registration administrators"


def get_new_client_notification_recipients():
    """
    :return: Users that should be notified when new client accounts are created.
    """
    group = Group.objects.get_by_natural_key(REGISTRATION_ADMIN_GROUP)
    users = get_user_model().objects.filter(groups__id=group.id)

    return users
