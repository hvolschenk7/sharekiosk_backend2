from allauth.account.models import EmailAddress
from faker import Faker

from sharekiosk_backend.users import utils
from sharekiosk_backend.users.tests.factories import UserFactory


def test_sync_user_email_address_primary_creates_new_primary_email_address():
    user = UserFactory.create()

    EmailAddress.objects.get_primary(
        user
    ).delete()  # Delete email_address that was auto-created by factory
    assert EmailAddress.objects.get_primary(user) is None

    utils.sync_user_email_address_primary(user)

    assert EmailAddress.objects.get_primary(user) is not None


def test_sync_user_email_address_primary_sets_existing_address_to_primary_email_address():
    user = UserFactory.create()

    email = EmailAddress.objects.get_primary(
        user
    )  # Change email_address that was auto-created by factory
    email.primary = False
    email.save()

    assert EmailAddress.objects.get_primary(user) is None

    utils.sync_user_email_address_primary(user)

    assert EmailAddress.objects.get_primary(user) is not None


def test_sync_user_email_address_primary_overwrites_existing_primary_address_instead_of_creating_another():
    user = UserFactory.create()

    assert EmailAddress.objects.filter(user=user).count() == 1

    user.email = Faker().email()  # Change primary address
    user.save()

    utils.sync_user_email_address_primary(user)
    assert EmailAddress.objects.filter(user=user).count() == 1
