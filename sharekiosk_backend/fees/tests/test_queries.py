from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ImproperlyConfigured
from django.utils import timezone

from sharekiosk_backend.clients.tests.factories import ClientGroupFixtureFactory
from sharekiosk_backend.core import utils
from sharekiosk_backend.fees.models import VAT, BrokerCommission, ExchangeFee, STT, IPL
from sharekiosk_backend.fees.tests.factories import (
    VATFactory,
    BrokerCommissionFactory,
    ExchangeFeeFactory,
    STTFactory,
    IPLFactory,
)


class TestBrokerCommissionQueryset:
    def test_get_commission_none_exists_raises_exception(self):
        with pytest.raises(ImproperlyConfigured):
            cg = ClientGroupFixtureFactory.create()
            BrokerCommission.objects.get_commission_rate(100, cg.id)

    def test_get_commission_rate_none_exists_for_period_raises_exception(self):
        with pytest.raises(ImproperlyConfigured):

            cg = ClientGroupFixtureFactory.create()
            today = timezone.now().date()

            BrokerCommissionFactory.create(
                client_group=cg, start=None, end=today - timedelta(days=1)
            )

            BrokerCommission.objects.get_commission_rate(100, cg.id)

    def test_get_commission_rate_for_period(self):
        cg = ClientGroupFixtureFactory.create()
        today = timezone.now().date()

        comms = BrokerCommissionFactory.create(
            client_group=cg,
            start=today - timedelta(days=1),
            end=today + timedelta(days=1),
            lower_limit=None,
            upper_limit=100,
        )

        assert BrokerCommission.objects.get_commission_rate(100, cg.id) == comms.rate

    def test_get_commission_rate_max_fee_override(self):
        cg = ClientGroupFixtureFactory.create()

        BrokerCommissionFactory.create(
            client_group=cg, lower_limit=None, upper_limit=100, rate=0.6
        )
        BrokerCommissionFactory.create(
            client_group=cg, lower_limit=101, upper_limit=None, rate=0.5
        )

        assert BrokerCommission.objects.get_commission_rate(
            Decimal(200), cg.id, max_fee_override=True
        ) == Decimal("0.6")

    def test_calc_commission(self):
        cg = ClientGroupFixtureFactory.create()
        BrokerCommissionFactory.create(
            client_group=cg, lower_limit=None, upper_limit=100, rate=0.6
        )

        assert BrokerCommission.objects.calc_commission(Decimal(100), cg.id) == Decimal(
            "0.60"
        )


class TestExchangeFeeQueryset:
    def test_get_fee_none_exists_raises_exception(self):
        with pytest.raises(ImproperlyConfigured):
            ExchangeFee.objects.get_fee_rate(100)

    def test_get_fee_rate_none_exists_for_period_raises_exception(self):
        with pytest.raises(ImproperlyConfigured):

            today = timezone.now().date()

            ExchangeFeeFactory.create(start=None, end=today - timedelta(days=1))

            ExchangeFee.objects.get_fee_rate(100)

    def test_get_fee_rate_for_period(self):
        today = timezone.now().date()

        fee = ExchangeFeeFactory.create(
            start=today - timedelta(days=1),
            end=today + timedelta(days=1),
            lower_limit=None,
            upper_limit=100,
        )

        assert ExchangeFee.objects.get_fee_rate(100) == fee.rate

    def test_calc_fee(self):
        ExchangeFeeFactory.create(lower_limit=None, upper_limit=100, rate=0.42)

        assert ExchangeFee.objects.calc_fee(Decimal(100)) == utils.round_decimal(
            Decimal("0.42")
        )

    def test_calc_fee_max_fee_override(self):
        ExchangeFeeFactory.create(lower_limit=None, upper_limit=100, rate=0.42)
        ExchangeFeeFactory.create(lower_limit=101, upper_limit=200, rate=0.30)

        assert ExchangeFee.objects.calc_fee(
            Decimal(200), max_fee_override=True
        ) == utils.round_decimal(Decimal("0.84"))


class TestSTTQueryset:
    def test_get_effective_rate_none_exists_raises_exception(self):
        with pytest.raises(ImproperlyConfigured):
            STT.objects.get_effective_rate()

    def test_get_effective_rate_none_exists_for_period_raises_exception(self):
        with pytest.raises(ImproperlyConfigured):

            today = timezone.now().date()

            STTFactory.create(start=None, end=today - timedelta(days=1))

            STT.objects.get_effective_rate()

    def test_get_effective_rate_for_period(self):
        today = timezone.now().date()

        stt = STTFactory.create(
            start=today - timedelta(days=1), end=today + timedelta(days=1)
        )

        assert STT.objects.get_effective_rate() == stt.rate

    def test_calc_stt(self):
        today = timezone.now().date()

        STTFactory.create(
            start=today - timedelta(days=1), end=today + timedelta(days=1), rate=15.00
        )

        assert STT.objects.calc_stt(100) == Decimal("15.00")


class TestIPLQueryset:
    def test_get_effective_rate_none_exists_raises_exception(self):
        with pytest.raises(ImproperlyConfigured):
            IPL.objects.get_effective_rate()

    def test_get_effective_rate_none_exists_for_period_raises_exception(self):
        with pytest.raises(ImproperlyConfigured):

            today = timezone.now().date()

            IPLFactory.create(start=None, end=today - timedelta(days=1))

            IPL.objects.get_effective_rate()

    def test_get_effective_rate_for_period(self):
        today = timezone.now().date()

        ipl = IPLFactory.create(
            start=today - timedelta(days=1), end=today + timedelta(days=1)
        )

        assert IPL.objects.get_effective_rate() == ipl.rate

    def test_calc_ipl(self):
        today = timezone.now().date()

        IPLFactory.create(
            start=today - timedelta(days=1), end=today + timedelta(days=1), rate=0.01
        )

        assert IPL.objects.calc_ipl(100) == Decimal("00.01")


class TestVATQueryset:
    def test_get_effective_rate_none_exists_raises_exception(self):
        with pytest.raises(ImproperlyConfigured):
            VAT.objects.get_effective_rate()

    def test_get_effective_rate_none_exists_for_period_raises_exception(self):
        with pytest.raises(ImproperlyConfigured):

            today = timezone.now().date()

            VATFactory.create(start=None, end=today - timedelta(days=1))

            VAT.objects.get_effective_rate()

    def test_get_effective_rate_for_period(self):
        today = timezone.now().date()

        vat = VATFactory.create(
            start=today - timedelta(days=1), end=today + timedelta(days=1)
        )

        assert VAT.objects.get_effective_rate() == vat.rate

    def test_calc_vat(self):
        today = timezone.now().date()

        VATFactory.create(
            start=today - timedelta(days=1), end=today + timedelta(days=1), rate=15.00
        )

        assert VAT.objects.calc_vat(100) == Decimal("15.00")
