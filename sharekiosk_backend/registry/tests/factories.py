from decimal import Decimal

from django.utils import timezone
from factory import DjangoModelFactory, Faker

from ..models import Holdings, Transaction


class HoldingsFactory(DjangoModelFactory):
    account_id = Faker("pyint")
    client_id = Faker("pyint")
    broker_id = "A_TRADE"

    last_update_time = timezone.now()

    symbol = Faker("pystr", min_chars=6, max_chars=6)

    locked_cash = Decimal(0.00)
    available_cash = Decimal(0.00)

    security_balance = available_security = locked_security = Decimal(
        0.00
    )

    class Meta:
        model = Holdings


class TransactionFactory(DjangoModelFactory):
    account_id = Faker("pyint")
    client_id = Faker("pyint")
    broker_id = Faker("pyint")
    broker_rep_id = Faker("pyint")

    last_update_time = date = timezone.now()

    symbol = Faker("pystr", min_chars=6, max_chars=6)

    transaction_type = 1

    reporting_code = Transaction.REPORTING_CODE_CHOICES.redemption
    description = Faker("word")

    quantity = price = 0.00

    trade_id = Faker("pyint")

    class Meta:
        model = Transaction
