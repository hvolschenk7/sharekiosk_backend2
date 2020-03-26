from decimal import Decimal, ROUND_HALF_UP

import pytest

from sharekiosk_backend.clients.models import MarketOrder
from sharekiosk_backend.fees import utils
from sharekiosk_backend.core import utils as core_utils

trade_quantities = [
    1_000,
    25_100,
    100_001,
    265_000,
    501_000,
    755_000,
    1_000_005,
    2_000_005,
    2_500_001,
    10_000_001,
    20_000_001,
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
        "2_530_938.50",
        "10_109_951.00",
        "20_199_201.00",
    ],
}

retail_seller = {
    "client_group_id": 1,
    "side": MarketOrder.SIDE_CHOICES.sell,
    "expected_result": [
        "983.80",
        "24_722.25",
        "98_611.00",
        "261_468.88",
        "494_785.10",
        "745_634.23",
        "987_599.96",
        "1_975_194.96",
        "2_475_313.50",
        "9_915_051.00",
        "19_850_801.00",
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
        "2_529_501.00",
        "10_104_201.00",
        "20_187_701.00",
    ],
}

private_seller = {
    "client_group_id": 2,
    "side": MarketOrder.SIDE_CHOICES.sell,
    "expected_result": [
        "984.95",
        "24_751.11",
        "98_668.50",
        "261_621.25",
        "495_073.17",
        "746_068.35",
        "988_174.96",
        "1_976_344.96",
        "2_476_751.00",
        "9_920_801.00",
        "19_862_301.00",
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
        "2_526_626.00",
        "10_092_701.00",
        "20_164_701.00",
    ],
}

institutional_seller = {
    "client_group_id": 3,
    "side": MarketOrder.SIDE_CHOICES.sell,
    "expected_result": [
        "988.40",
        "24_808.84",
        "98_841.00",
        "261_926.00",
        "495_649.32",
        "746_936.60",
        "989_324.96",
        "1_978_644.96",
        "2_479_626.00",
        "9_932_301.00",
        "19_885_301.00",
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
