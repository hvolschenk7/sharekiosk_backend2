import datetime

import factory
from factory import DjangoModelFactory, Faker

from atrade_backend.market.models import Security, MarketData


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


class MarketDataFactory(DjangoModelFactory):

    security = factory.SubFactory(SecurityFactory)

    date = Faker("past_date", start_date="-30d", tzinfo=None)
    time =datetime.time(hour=0, minute=0, second=0)
    opening_price = 1.00
    closing_price = 2.00
    high_price = 2.50
    low_price = 0.50
    total_volume = 100.00
    total_value = 200.00

    class Meta:
        model = MarketData
