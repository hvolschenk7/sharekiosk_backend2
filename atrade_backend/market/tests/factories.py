from factory import DjangoModelFactory, Faker

from atrade_backend.market.models import Security


class SecurityFactory(DjangoModelFactory):

    id = Faker("pystr", max_chars=20)

    quantity = Faker("pyint")
    ex_destination = "4 AXT Showcase"
    security_desc = "TEST"
    security_type = "CS"
    security_exchange = "4 AXT Showcase"
    market_depth = 5
    security_trading_status = 24  # Open
    min_trade_vol = 1
    channel = "South African Equities"
    reference_price = Faker("pyint")

    class Meta:
        model = Security
