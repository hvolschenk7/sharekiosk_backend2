from factory import DjangoModelFactory, Faker

from ..models import Broker


class BrokerFactory(DjangoModelFactory):
    name = Faker("company")
    registry_id = Faker("pyint")
    exchange_id = Faker("pyint")
    socgen_reference_number = Faker("word")

    schema_name = Faker("word")

    class Meta:
        model = Broker
        django_get_or_create = ["registry_id"]

    @classmethod
    def _create(cls, model_class, *args, **kwargs):
        raise NotImplementedError(
            "Creating brokers on the fly that have been initialised properly with a complete"
            "schema is tricky. As a result, this method has not been implemented yet. Use"
            "'build' instead or retrieve the default test broker tenant using "
            "'connection.get_tenant'."
        )
