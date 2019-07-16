from django.core import mail
from faker import Faker

from sharekiosk_backend.clients.models import JuristicPersonModel
from ...users.tests.factories import UserFactory


class TestUser:
    def test_user_get_absolute_url(self, user):
        assert user.get_absolute_url() == f"/users/{user.uuid}/"

    def test_get_full_name(self):
        user = UserFactory.build(first_name="John", last_name="Doe")
        assert user.get_full_name() == "John Doe"

    def test_get_full_name_none(self, user):
        user.first_name = ""
        user.last_name = ""
        assert user.get_full_name() is None

    def test_get_full_name_first_only(self):
        user = UserFactory.build(first_name="John", last_name="")
        assert user.get_full_name() == "John"

    def test_get_full_name_last_only(self):
        user = UserFactory.build(first_name="", last_name="Doe")
        assert user.get_full_name() == "Doe"

    def test_get_short_name(self):
        user = UserFactory.build(first_name="John")
        assert user.get_short_name() == "John"

    def test_get_short_name_last_only(self):
        user = UserFactory.build(first_name="", last_name="Doe")
        assert user.get_short_name() == JuristicPersonModel.DEFAULT_NAME

    def test_save_sends_email_confirmation_link_if_email_address_changes(self):
        user = UserFactory.create()

        user.email = Faker().email()
        user.save()

        assert "Please confirm your email address" in mail.outbox[0].subject
