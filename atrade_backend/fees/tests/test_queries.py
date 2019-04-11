from datetime import timedelta

from django.utils import timezone

from atrade_backend.fees.models import VAT
from atrade_backend.fees.tests.factories import VATFactory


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
