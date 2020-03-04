from decimal import Decimal, ROUND_HALF_UP

import pytest

from sharekiosk_backend.clients.models import MarketOrder
from sharekiosk_backend.fees import utils
from sharekiosk_backend.core import utils as core_utils

trade_quantities = [
    1000,
    25100,
    100_001,
    265_000,
    501_000,
    755_000,
    1_000_005,
    2_000_005,
]


retail_buyer = {
    "client_group_id": 1,
    "side": MarketOrder.SIDE_CHOICES.buy,
    "expected_result": [
        "1018.60",
        "25_537.99",
        "101_631.00",
        "269_167.12",
        "508_417.30",
        "766_177.77",
        "1_014_810.05",
        "2_029_615.05",
    ],
}

retail_seller = {
    "client_group_id": 1,
    "side": MarketOrder.SIDE_CHOICES.sell,
    "expected_result": [
        "983.90",
        "24_724.76",
        "98_621.00",
        "261_495.38",
        "494_835.20",
        "745_709.73",
        "987_699.96",
        "1_975_394.96",
    ],
}

private_buyer = {
    "client_group_id": 2,
    "side": MarketOrder.SIDE_CHOICES.buy,
    "expected_result": [
        "1_017.45",
        "25_509.13",
        "101_573.50",
        "269_014.75",
        "508_129.23",
        "765_743.65",
        "1_014_235.05",
        "2_028_465.05",
    ],
}

private_seller = {
    "client_group_id": 2,
    "side": MarketOrder.SIDE_CHOICES.sell,
    "expected_result": [
        "985.05",
        "24_753.62",
        "98_678.50",
        "261_647.75",
        "495_123.27",
        "746_143.85",
        "988_274.96",
        "1_976_544.96",
    ],
}

institutional_buyer = {
    "client_group_id": 3,
    "side": MarketOrder.SIDE_CHOICES.buy,
    "expected_result": [
        "1_014.00",
        "25_451.40",
        "101_401.00",
        "268_710.00",
        "507_553.08",
        "764_875.40",
        "1_013_085.05",
        "2_026_165.05",
    ],
}

institutional_seller = {
    "client_group_id": 3,
    "side": MarketOrder.SIDE_CHOICES.sell,
    "expected_result": [
        "988.50",
        "24_811.35",
        "98_851.00",
        "261_952.50",
        "495_699.42",
        "747_012.10",
        "989_424.96",
        "1_978_844.96",
    ],
}


@pytest.mark.parametrize(
    "trading_scenario",
    [
        retail_buyer,
        retail_seller,
        private_buyer,
        private_seller,
        institutional_buyer,
        institutional_seller,
    ],
)
def test_calc_fee_estimate_all_permutations_according_to_official_fee_tables(
    trading_scenario, client_group_fixtures, fee_fixtures
):

    for idx, quantity in enumerate(trade_quantities):
        assert utils.calc_fee_estimate(
            quantity,
            1.0,
            trading_scenario["side"],
            trading_scenario["client_group_id"],
            max_fee_override=False,
        )["total_trade_value"] == Decimal(trading_scenario["expected_result"][idx])


# See: https://github.com/pallidus-fintech/sharekiosk_backend/issues/169
def test_calc_fee_estimate_ignores_cents(fee_fixtures):

    assert utils.calc_fee_estimate(
        757_576, 0.66, MarketOrder.SIDE_CHOICES.buy, "1", max_fee_override=False
    )["total_trade_value"] == core_utils.round_decimal(
        Decimal(507_862.66), rounding=ROUND_HALF_UP
    )
