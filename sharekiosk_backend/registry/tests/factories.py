from decimal import Decimal

from django.utils import timezone
from factory import DjangoModelFactory, Faker

from ..models import ArchivedHoldings, Transaction, Account, Position


class AccountFactory(DjangoModelFactory):
    account_id = Faker("uuid4", cast_to=lambda x: x.hex)
    client_id = Faker("uuid4", cast_to=lambda x: x.hex)
    broker_id = "A_TRADE"

    last_update_time = timezone.now()

    balance = available = locked = Decimal(0.00)

    class Meta:
        model = Account


class PositionFactory(DjangoModelFactory):
    account_id = Faker("uuid4", cast_to=lambda x: x.hex)
    client_id = Faker("uuid4", cast_to=lambda x: x.hex)
    broker_id = "A_TRADE"

    symbol = Faker("pystr", min_chars=6, max_chars=6)
    security_id = Faker("pystr", min_chars=10, max_chars=10)

    last_update_time = timezone.now()

    balance = available = locked = value = avg_price = Decimal(0.00)

    class Meta:
        model = Position


class HoldingsFactory(DjangoModelFactory):
    account_id = Faker("pyint")
    client_id = Faker("pyint")
    broker_id = "A_TRADE"

    last_update_time = timezone.now()

    symbol = Faker("pystr", min_chars=6, max_chars=6)

    cash_balance = available_cash = locked_cash = Decimal(0.00)

    security_balance = available_security = locked_security = Decimal(0.00)

    class Meta:
        model = ArchivedHoldings


class TransactionFactory(DjangoModelFactory):
    account_id = Faker("uuid4", cast_to=lambda x: x.hex)
    registry_id = Faker("pyint")
    broker_id = Faker("word")
    broker_rep_id = Faker("word")

    security_id = Faker("pyint")
    symbol = Faker("pystr", min_chars=6, max_chars=6)

    date = timezone.now()

    quantity = Faker("pyint")
    price = Faker("pyint")

    trade_id = Faker("pyint")
    transaction_type = Transaction.TYPE_CHOICES.trade
    transaction_subtype = 0

    amount = Faker("pyint")
    client_id = Faker("pyint")

    class Meta:
        model = Transaction
