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
        "1_018.71",
        "25_540.88",
        "101_642.50",
        "269_197.60",
        "508_474.92",
        "766_264.60",
        "1_014_925.05",
        "2_029_845.05",
        "2_530_976.00",
        "10_110_101.00",
        "20_199_501.00",
    ],
}

retail_seller = {
    "client_group_id": 1,
    "side": MarketOrder.SIDE_CHOICES.sell,
    "expected_result": [
        "983.79",
        "24_721.87",
        "98_609.50",
        "261_464.90",
        "494_777.58",
        "745_622.90",
        "987_584.96",
        "1_975_164.96",
        "2_475_276.00",
        "9_914_901.00",
        "19_850_501.00",
    ],
}

private_buyer = {
    "client_group_id": 2,
    "side": MarketOrder.SIDE_CHOICES.buy,
    "expected_result": [
        "1_017.56",
        "25_512.01",
        "101_585.00",
        "269_045.22",
        "508_186.84",
        "765_830.47",
        "1_014_350.05",
        "2_028_695.05",
        "2_529_538.50",
        "10_104_351.00",
        "20_188_001.00",
    ],
}

private_seller = {
    "client_group_id": 2,
    "side": MarketOrder.SIDE_CHOICES.sell,
    "expected_result": [
        "984.94",
        "24_750.74",
        "98_667.00",
        "261_617.28",
        "495_065.66",
        "746_057.03",
        "988_159.96",
        "1_976_314.96",
        "2_476_713.50",
        "9_920_651.00",
        "19_862_001.00",
    ],
}

institutional_buyer = {
    "client_group_id": 3,
    "side": MarketOrder.SIDE_CHOICES.buy,
    "expected_result": [
        "1_014.11",
        "25_454.28",
        "101_412.50",
        "268_740.47",
        "507_610.69",
        "764_962.22",
        "1_013_200.05",
        "2_026_395.05",
        "2_526_663.50",
        "10_092_851.00",
        "20_165_001.00",
    ],
}

institutional_seller = {
    "client_group_id": 3,
    "side": MarketOrder.SIDE_CHOICES.sell,
    "expected_result": [
        "988.39",
        "24_808.47",
        "98_839.50",
        "261_922.03",
        "495_641.81",
        "746_925.28",
        "989_309.96",
        "1_978_614.96",
        "2_479_588.50",
        "9_932_151.00",
        "19_885_001.00",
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
        assert (
            utils.calc_fee_estimate(
                quantity,
                1.0,
                trading_scenario["side"],
                trading_scenario["client_group_id"],
            )["total_trade_value"]
            == Decimal(trading_scenario["expected_result"][idx])
        )


# See: https://github.com/a-trade-brokerage/sharekiosk_backend/issues/169
def test_calc_fee_estimate_ignores_cents(fee_fixtures):

    assert utils.calc_fee_estimate(757_576, 0.66, MarketOrder.SIDE_CHOICES.buy, "1")[
        "total_trade_value"
    ] == core_utils.round_decimal(Decimal(507_920.16), rounding=ROUND_HALF_UP)
