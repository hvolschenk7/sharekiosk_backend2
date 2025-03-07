from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group

BROKER_ADMIN_GROUP = "Broker administrators"
REGISTRATION_ADMIN_GROUP = "Registration administrators"
AUTHORISED_REPRESENTATIVES_GROUP = "Authorised representatives"
TRADERS_GROUP = "Traders"


def get_group_members(*group_names):
    """
    Get all users that belong to a specific authorisation Group(s).

    :param group_names: The natural names of the groups
    :return: A QuerySet of Users that belong to this Group.
    """
    group_ids = Group.objects.values_list("id", flat=True).filter(name__in=group_names)
    users = get_user_model().objects.filter(groups__id__in=group_ids)

    return set(users)

def get_system_user():
    """
    :return: The system user.
    """
    return get_user_model().objects.filter(username="system").first()


def get_new_client_notification_recipients():
    """
    :return: Users that should be notified when new client accounts are created.
    """
    return get_group_members(REGISTRATION_ADMIN_GROUP)


def get_client_registry_approval_notification_recipients():
    """
    :return: Users that should be notified when a client record has been approved by the registry.
    """
    return get_group_members(REGISTRATION_ADMIN_GROUP)


def get_manual_order_approval_required_notification_recipients():
    """
    :return: Users that should be notified when an order requires manual approval.
    """
    return get_group_members(AUTHORISED_REPRESENTATIVES_GROUP, TRADERS_GROUP)


def get_exchange_news_recipients():
    """
    :return: Users that should be notified whenever the exchange publishes news items.
    """
    return get_group_members(BROKER_ADMIN_GROUP)
