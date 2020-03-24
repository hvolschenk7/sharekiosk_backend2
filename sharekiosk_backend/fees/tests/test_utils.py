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
        "1_018.70",
        "25_540.50",
        "101_641.00",
        "269_193.62",
        "508_467.40",
        "766_253.27",
        "1_014_910.05",
        "2_029_815.05",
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
        "1_017.55",
        "25_511.64",
        "101_583.50",
        "269_041.25",
        "508_179.33",
        "765_819.15",
        "1_014_335.05",
        "2_028_665.05",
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
        "1_014.10",
        "25_453.91",
        "101_411.00",
        "268_736.50",
        "507_603.18",
        "764_950.90",
        "1_013_185.05",
        "2_026_365.05",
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
        Decimal(507_912.66), rounding=ROUND_HALF_UP
    )
