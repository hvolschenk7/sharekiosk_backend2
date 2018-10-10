from factory import DjangoModelFactory, Faker

from ..models import Broker


class BrokerFactory(DjangoModelFactory):
    name = Faker("company")
    registry_id = Faker("pyint")
    exchange_id = Faker("pyint")

    class Meta:
        model = Broker
