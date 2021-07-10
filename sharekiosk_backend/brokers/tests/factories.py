from typing import Sequence, Any

import factory
from django.db import connection
from factory import Faker
from factory.django import DjangoModelFactory

from ..models import Broker, RepresentativeID


class BrokerFactory(DjangoModelFactory):
    name = Faker("company")
    registry_id = Faker("pyint")
    exchange_id = Faker("pyint")
    socgen_reference_number = Faker("word")

    schema_name = Faker("word")

    class Meta:
        model = Broker
        django_get_or_create = ("registry_id",)

    @classmethod
    def _create(cls, model_class, *args, **kwargs):
        # See sharekiosk_backend.conftest.django_db_setup for example of how a broker (i.e. tenant) can be configured
        raise NotImplementedError(
            "Creating brokers on the fly that have been initialised properly with a complete "
            "schema is tricky. As a result, this method has not been implemented yet. Use"
            "'build' instead or retrieve the default test broker tenant using "
            "'connection.tenant'."
        )


class RepresentativeIDFactory(DjangoModelFactory):
    registry_id = Faker("pystr", max_chars=36)

    @factory.post_generation
    def broker(self, create: bool, extracted: Sequence[Any], **kwargs):
        if extracted is None:
            self.broker = (
                connection.tenant
            )  # Link to current test broker / tenant by default

    class Meta:
        model = RepresentativeID
