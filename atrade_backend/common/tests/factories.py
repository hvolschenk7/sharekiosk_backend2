from factory import DjangoModelFactory
from factory import Faker

from ..models import ConnectionStatus


class ConnectionStatusFactory(DjangoModelFactory):
    host = Faker("ipv4")
    port = Faker("pyint")

    class Meta:
        model = ConnectionStatus
