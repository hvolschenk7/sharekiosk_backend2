import random

import factory
from factory import Faker
from factory.django import DjangoModelFactory

from sharekiosk_backend.fees.models import VAT, ExchangeFee, BrokerCommission, STT, IPL


class BrokerCommissionFactory(DjangoModelFactory):

    rate = Faker("pydecimal", left_digits=0, right_digits=2, positive=True)
    lower_limit = Faker("pydecimal", left_digits=9, right_digits=0, positive=True)

    @factory.post_generation
    def upper_limit(self, create, extracted, **kwargs):
        if extracted is not None:
            self.upper_limit = extracted
            return

        lower_limit = getattr(self, "lower_limit", None)
        if lower_limit is not None:
            self.upper_limit = lower_limit + random.randint(10000, 100_000)

    class Meta:
        model = BrokerCommission


class STTFactory(DjangoModelFactory):

    rate = Faker("pydecimal", left_digits=2, right_digits=2, positive=True)

    class Meta:
        model = STT


class IPLFactory(DjangoModelFactory):

    rate = Faker("pydecimal", left_digits=2, right_digits=2, positive=True)

    class Meta:
        model = IPL


class VATFactory(DjangoModelFactory):

    rate = Faker("pydecimal", left_digits=2, right_digits=2, positive=True)

    class Meta:
        model = VAT


class ExchangeFeeFactory(DjangoModelFactory):

    rate = Faker("pydecimal", left_digits=0, right_digits=2, positive=True)
    lower_limit = Faker("pydecimal", left_digits=9, right_digits=0, positive=True)

    @factory.post_generation
    def upper_limit(self, create, extracted, **kwargs):
        if extracted is not None:
            self.upper_limit = extracted
            return

        lower_limit = getattr(self, "lower_limit", None)
        if lower_limit is not None:
            self.upper_limit = lower_limit + random.randint(10000, 100_000)

    class Meta:
        model = ExchangeFee
