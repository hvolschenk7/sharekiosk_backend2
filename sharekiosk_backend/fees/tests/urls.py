from django.urls import reverse, resolve

from sharekiosk_backend.clients.models import MarketOrder


def test_fee_estimate():
    assert (
        reverse(
            "fees:fee_estimate_view_v1",
            kwargs={
                "quantity": 10,
                "price": 2.50,
                "side": MarketOrder.SIDE_CHOICES.buy,
            },
        )
        == f"/fees/api/v1/estimate/10/2.5/{MarketOrder.SIDE_CHOICES.buy}/"
    )
    assert (
        resolve(
            f"/fees/api/v1/estimate/10/2.5/{MarketOrder.SIDE_CHOICES.buy}/"
        ).view_name
        == "fees:fee_estimate_view_v1"
    )
