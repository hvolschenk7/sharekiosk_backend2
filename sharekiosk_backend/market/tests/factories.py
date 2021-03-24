import datetime

import factory.fuzzy
from factory import Faker
from factory.django import DjangoModelFactory

from sharekiosk_backend.market.models import (
    Security,
    MarketData,
    MarketDataEntry,
    SecurityTradingStatus,
)


class SecurityFactory(DjangoModelFactory):

    id = Faker("pystr", max_chars=20)

    symbol = Faker("pystr", max_chars=10)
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
        django_get_or_create = ("id",)


class SecurityTradingStatusFactory(DjangoModelFactory):

    security = factory.SubFactory(SecurityFactory)
    status = factory.fuzzy.FuzzyChoice(
        [choice[0] for choice in SecurityTradingStatus.TRADING_STATUS]
    )

    class Meta:
        model = SecurityTradingStatus


class MarketDataFactory(DjangoModelFactory):

    security = factory.SubFactory(SecurityFactory)

    date = Faker("past_date", start_date="-30d", tzinfo=None)
    time = datetime.time(hour=0, minute=0, second=0)
    opening_price = 1.00
    closing_price = 2.00
    high_price = 2.50
    low_price = 0.50
    total_volume = 100.00
    total_value = 200.00

    class Meta:
        model = MarketData


class MarketDataEntryFactory(DjangoModelFactory):

    security = factory.SubFactory(SecurityFactory)

    price = Faker("pydecimal", left_digits=4, right_digits=0, positive=True)
    entry_type = factory.fuzzy.FuzzyChoice(
        [choice[0] for choice in MarketDataEntry.TYPE_CHOICES]
    )
    date = Faker("past_date", start_date="-30d", tzinfo=None)
    time = datetime.time(hour=0, minute=0, second=0)

    class Meta:
        model = MarketDataEntry
