from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group

BROKER_ADMIN_GROUP = "Broker administrators"
REGISTRATION_ADMIN_GROUP = "Registration administrators"
AUTHORISED_REPRESENTATIVES_GROUP = "Authorised representatives"
TRADERS_GROUP = "Traders"


def get_group_members(group_name):
    """
    Get all users that belong to a specific authorisation Group.

    :param group_name: The natural name of the group
    :return: A QuerySet of Users that belong to this Group.
    """
    group = Group.objects.get_by_natural_key(group_name)
    users = get_user_model().objects.filter(groups__id=group.id)

    return users


def get_new_client_notification_recipients():
    """
    :return: Users that should be notified when new client accounts are created.
    """
    return get_group_members(REGISTRATION_ADMIN_GROUP)


def get_manual_order_approval_required_notification_recipients():
    """
    :return: Users that should be notified when an order requires manual approval.
    """
    return list(get_group_members(AUTHORISED_REPRESENTATIVES_GROUP)) + list(
        get_group_members(TRADERS_GROUP)
    )


def get_exchange_news_recipients():
    """
    :return: Users that should be notified whenever the exchange publishes news items.
    """
    return get_group_members(BROKER_ADMIN_GROUP)
