import pytest
from faker import Faker

from ...clients.tests.factories import IndividualClientFactory

fake = Faker()


@pytest.fixture
def another_logged_in_user(client, django_user_model):
    # Need a local fixture here with a reference to a user in order to avoid pytest teardown issues
    # on the created_by and modified_by fields.
    username = fake.name()
    password = fake.word()
    user = django_user_model.objects.create_user(username=username, password=password)
    client.login(username=username, password=password)

    return user


class TestUserTimeStampedModel:
    def test_created_by(self, logged_in_user):
        client = IndividualClientFactory.create()
        assert client.created_by == logged_in_user

    def test_modified_by(
        self, django_user_model, logged_in_user, another_logged_in_user, monkeypatch
    ):
        client = IndividualClientFactory.create()

        def get_current_authenticated_user():
            return another_logged_in_user

        monkeypatch.setattr(
            "atrade_backend.common.fields.get_current_authenticated_user",
            get_current_authenticated_user,
        )
        client.broker_account_id = "1234567890"
        client.save()

        assert client.created_by == logged_in_user
        assert client.modified_by == another_logged_in_user
