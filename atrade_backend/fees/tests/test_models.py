from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from atrade_backend.fees.models import VAT
from atrade_backend.fees.tests.factories import VATFactory, ExchangeFeeFactory


class TestVAT:
    def test_get_effective_rate(self):

        today = timezone.now().date()
        vat_start = today - timedelta(days=5)

        old_end = vat_start - timedelta(days=1)
        old_vat = VATFactory.create(
            start=None,
            end=old_end
        )

        current_vat = VATFactory.create(
            start=vat_start,
            end=None
        )

        assert VAT.objects.get_effective_rate() == current_vat.rate

    def test_clean_validates_no_overlap(self):
        with pytest.raises(ValidationError):
            today = timezone.now().date()
            vat_start = today - timedelta(days=1)
            old_end = vat_start + timedelta(days=1)

            old_vat = VATFactory.create(
                start=None,
                end=old_end
            )

            vat = VATFactory.create(
                start=vat_start,
                end=None
            )

            vat.clean()

    def test_str(self):
        vat = VATFactory.build()
        assert str(vat) == f"{vat.rate}%"


class TestExchangeFees:

    def test_validate_no_overlap_different_dates_are_ok(self):
        today = timezone.now().date()

        start = today - timedelta(days=100)
        end = today - timedelta(days=1)

        lower_limit = 1_000
        upper_limit = 10_000

        fee_1 = ExchangeFeeFactory.build(
            start=start,
            end=end,
            lower_limit=lower_limit,
            upper_limit=upper_limit,
        )

        fee_1.save()

        fee_2 = ExchangeFeeFactory.build(
            start=end + timedelta(days=1),
            end=None,
            lower_limit=lower_limit,
            upper_limit=upper_limit
        )

        fee_2.validate_no_overlap()

    def test_validate_no_overlap_different_limits_are_ok(self):
        today = timezone.now().date()

        start = today - timedelta(days=100)
        end = today - timedelta(days=1)

        lower_limit = 1_000
        upper_limit = 10_000

        fee_1 = ExchangeFeeFactory.build(
            start=start,
            end=end,
            lower_limit=lower_limit,
            upper_limit=upper_limit,
        )

        fee_1.save()

        fee_2 = ExchangeFeeFactory.build(
            start=end,
            end=end,
            lower_limit=upper_limit + 1,
            upper_limit=upper_limit + 999
        )

        fee_2.validate_no_overlap()

    def test_validate_no_overlap_overlapping_limits_within_same_date_range_raises_exception(self):
        with pytest.raises(ValidationError):
            today = timezone.now().date()

            start = today - timedelta(days=100)
            end = today - timedelta(days=1)

            lower_limit = 1_000
            upper_limit = 10_000

            fee_1 = ExchangeFeeFactory.build(
                start=start,
                end=end,
                lower_limit=lower_limit,
                upper_limit=upper_limit,
            )

            fee_1.save()

            fee_2 = ExchangeFeeFactory.build(
                start=end,
                end=end,
                lower_limit=upper_limit - 1,
                upper_limit=upper_limit + 999
            )

            fee_2.validate_no_overlap()

    def test_str(self):
        fee = ExchangeFeeFactory.build(
            rate=0.60,
            lower_limit=0,
            upper_limit=25_000
        )
        assert str(fee) == "0 - 25000: 0.60%"
