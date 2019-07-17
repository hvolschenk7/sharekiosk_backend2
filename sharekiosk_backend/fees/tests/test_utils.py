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
        "1_019.98",
        "25_543.76",
        "101_596.50",
        "268_923.32",
        "507_841.15",
        "764_441.27",
        "1_011_935.04",
        "2_022_715.04",
    ],
}

retail_seller = {
    "client_group_id": 1,
    "side": MarketOrder.SIDE_CHOICES.sell,
    "expected_result": [
        "982.52",
        "24_718.99",
        "98_655.50",
        "261_739.18",
        "495_411.35",
        "747_446.23",
        "990_574.97",
        "1_982_294.97",
    ],
}

private_buyer = {
    "client_group_id": 2,
    "side": MarketOrder.SIDE_CHOICES.buy,
    "expected_result": [
        "1_018.83",
        "25_514.90",
        "101_539.00",
        "268_770.95",
        "507_553.08",
        "764_007.15",
        "1_011_360.04",
        "2_021_565.04",
    ],
}

private_seller = {
    "client_group_id": 2,
    "side": MarketOrder.SIDE_CHOICES.sell,
    "expected_result": [
        "983.67",
        "24_747.85",
        "98_713.00",
        "261_891.55",
        "495_699.42",
        "747_880.35",
        "991_149.97",
        "1_983_444.97",
    ],
}

institutional_buyer = {
    "client_group_id": 3,
    "side": MarketOrder.SIDE_CHOICES.buy,
    "expected_result": [
        "1_015.38",
        "25_457.17",
        "101_366.50",
        "268_466.20",
        "506_976.93",
        "763_138.90",
        "1_010_210.04",
        "2_019_265.04",
    ],
}

institutional_seller = {
    "client_group_id": 3,
    "side": MarketOrder.SIDE_CHOICES.sell,
    "expected_result": [
        "987.12",
        "24_805.58",
        "98_885.50",
        "262_196.30",
        "496_275.57",
        "748_748.60",
        "992_299.97",
        "1_985_744.97",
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
        Decimal(507_402.66), rounding=ROUND_HALF_UP
    )
