from datetime import timedelta
from decimal import Decimal

from django.utils import timezone

from atrade_backend.clients.tests.factories import ClientGroupFixtureFactory
from atrade_backend.core import utils
from atrade_backend.fees.models import VAT, BrokerCommission, ExchangeFee, STT
from atrade_backend.fees.tests.factories import VATFactory, BrokerCommissionFactory, ExchangeFeeFactory, STTFactory


class TestBrokerCommissionQueryset:
    def test_get_commission_none_exists_returns_none(self):
        cg = ClientGroupFixtureFactory.create()
        assert BrokerCommission.objects.get_commission_rate(100, cg.id) is None

    def test_get_commission_rate_none_exists_for_period_returns_none(self):
        cg = ClientGroupFixtureFactory.create()
        today = timezone.now().date()

        BrokerCommissionFactory.create(
            client_group=cg,
            start=None,
            end=today - timedelta(days=1)
        )

        assert BrokerCommission.objects.get_commission_rate(100, cg.id) is None

    def test_get_commission_rate_for_period(self):
        cg = ClientGroupFixtureFactory.create()
        today = timezone.now().date()

        comms = BrokerCommissionFactory.create(
            client_group=cg,
            start=today - timedelta(days=1),
            end=today + timedelta(days=1),
            lower_limit=None,
            upper_limit=100
        )

        assert BrokerCommission.objects.get_commission_rate(100, cg.id) == comms.rate

    def test_calc_commission(self):
        cg = ClientGroupFixtureFactory.create()
        BrokerCommissionFactory.create(
            client_group=cg,
            lower_limit=None,
            upper_limit=100,
            rate=0.6
        )

        assert BrokerCommission.objects.calc_commission(100, cg.id) == utils.round_decimal(Decimal(100 * 0.6 / 100))


class TestExchangeFeeQueryset:
    def test_get_fee_none_exists_returns_none(self):
        assert ExchangeFee.objects.get_fee_rate(100) is None

    def test_get_fee_rate_none_exists_for_period_returns_none(self):
        today = timezone.now().date()

        ExchangeFeeFactory.create(
            start=None,
            end=today - timedelta(days=1)
        )

        assert ExchangeFee.objects.get_fee_rate(100) is None

    def test_get_fee_rate_for_period(self):
        today = timezone.now().date()

        fee = ExchangeFeeFactory.create(
            start=today - timedelta(days=1),
            end=today + timedelta(days=1),
            lower_limit=None,
            upper_limit=100
        )

        assert ExchangeFee.objects.get_fee_rate(100) == fee.rate

    def test_calc_fee(self):
        ExchangeFeeFactory.create(
            lower_limit=None,
            upper_limit=100,
            rate=0.42
        )

        assert ExchangeFee.objects.calc_fee(100) == utils.round_decimal(Decimal(100 * 0.42 / 100))
        

class TestSTTQueryset:
    def test_get_effective_rate_none_exists_returns_none(self):
        assert STT.objects.get_effective_rate() is None

    def test_get_effective_rate_none_exists_for_period_returns_none(self):
        today = timezone.now().date()

        STTFactory.create(
            start=None,
            end=today - timedelta(days=1)
        )

        assert STT.objects.get_effective_rate() is None

    def test_get_effective_rate_for_period(self):
        today = timezone.now().date()

        stt = STTFactory.create(
            start=today - timedelta(days=1),
            end=today + timedelta(days=1)
        )

        assert STT.objects.get_effective_rate() == stt.rate

    def test_calc_stt(self):
        today = timezone.now().date()

        STTFactory.create(
            start=today - timedelta(days=1),
            end=today + timedelta(days=1),
            rate=15.00
        )

        assert STT.objects.calc_stt(100) == 15.00


class TestVATQueryset:
    def test_get_effective_rate_none_exists_returns_none(self):
        assert VAT.objects.get_effective_rate() is None

    def test_get_effective_rate_none_exists_for_period_returns_none(self):
        today = timezone.now().date()

        VATFactory.create(
            start=None,
            end=today - timedelta(days=1)
        )

        assert VAT.objects.get_effective_rate() is None

    def test_get_effective_rate_for_period(self):
        today = timezone.now().date()

        vat = VATFactory.create(
            start=today - timedelta(days=1),
            end=today + timedelta(days=1)
        )

        assert VAT.objects.get_effective_rate() == vat.rate

    def test_calc_vat(self):
        today = timezone.now().date()

        VATFactory.create(
            start=today - timedelta(days=1),
            end=today + timedelta(days=1),
            rate=15.00
        )

        assert VAT.objects.calc_vat(100) == 15.00
