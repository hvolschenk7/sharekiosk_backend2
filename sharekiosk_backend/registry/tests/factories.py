from decimal import Decimal

import factory
from django.utils import timezone
from factory import Faker
from factory.django import DjangoModelFactory

from ..models import Transaction, Account, Position


class AccountFactory(DjangoModelFactory):
    id = Faker("pyint")
    client = factory.SubFactory(
        "sharekiosk_backend.clients.tests.factories.IndividualClientFactory"
    )

    last_update_time = timezone.now()

    balance = available = locked = Decimal(0.00)

    class Meta:
        model = Account
        django_get_or_create = ("id",)


class PositionFactory(DjangoModelFactory):
    account = factory.SubFactory(AccountFactory)

    symbol = Faker("pystr", min_chars=6, max_chars=6)
    security_id = Faker("pystr", min_chars=10, max_chars=10)

    last_update_time = timezone.now()

    balance = available = locked = value = avg_price = Decimal(0.00)

    class Meta:
        model = Position


class TransactionFactory(DjangoModelFactory):
    account = factory.SubFactory(AccountFactory)

    registry_id = Faker("pyint")
    broker_rep_id = Faker("word")

    security_id = Faker("pyint")
    symbol = Faker("pystr", min_chars=6, max_chars=6)

    date = timezone.now()

    quantity = Faker("pyint")
    price = Faker("pyint")

    trade_id = Faker("pyint")
    type = Transaction.TYPE_CHOICES.trade
    subtype = 0

    amount = Faker("pyint")

    class Meta:
        model = Transaction
