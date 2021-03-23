from typing import Any, Sequence

from allauth.account.models import EmailAddress
from django.contrib.auth import get_user_model
import factory
import faker
from factory.django import DjangoModelFactory

from rest_framework.authtoken.models import Token

from sharekiosk_backend.brokers.tests.factories import RepresentativeIDFactory

fake = faker.Faker()


def get_test_password():
    return "!TestPWD123"


class UserFactory(DjangoModelFactory):
    """
    Returns a complete user instance that:
        1. Simulates having confirmed its primary email address already
        2. Has a Token that can be used for testing HTTP Authentication-based API views
    """

    username = factory.Faker("user_name")
    password = factory.PostGenerationMethodCall("set_password", get_test_password())

    first_name = factory.Faker("first_name")
    last_name = factory.Faker("last_name")

    auth_token = factory.RelatedFactory(
        "sharekiosk_backend.users.tests.factories.TokenFactory", "user"
    )

    is_staff = False
    is_active = True

    @factory.post_generation
    def email(self, create: bool, extracted: Sequence[Any], **kwargs):
        if extracted is None:
            self.email = f"{self.first_name}.{self.last_name}@{fake.domain_name()}"

        if create is True:
            EmailAddressFactory.create(user=self, email=self.email)

    @factory.post_generation
    def broker_rep_id(self, create: bool, extracted: Sequence[Any], **kwargs):
        if extracted is not None:
            self.broker_rep_id = extracted

        elif create is False and getattr(self, "broker_rep_id", None) is None:
            self.broker_rep_id = RepresentativeIDFactory.build()

    class Meta:
        model = get_user_model()
        django_get_or_create = ["username"]


class TokenFactory(DjangoModelFactory):

    user = factory.SubFactory(UserFactory, auth_token=None)

    class Meta:
        model = Token


class EmailAddressFactory(DjangoModelFactory):

    user = factory.SubFactory(UserFactory)
    email = factory.Faker("email")

    verified = True
    primary = True

    class Meta:
        model = EmailAddress
