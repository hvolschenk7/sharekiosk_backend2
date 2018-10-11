from ..models import Holdings
from .factories import HoldingsFactory


class TestHoldings:
    def test_is_cash(self):
        holdings = HoldingsFactory.build(
            symbol=Holdings.CASH_SYMBOL, security_id=Holdings.CASH_ID
        )
        assert holdings.is_cash is True

    def test_is_not_cash(self):
        holdings = HoldingsFactory.build()
        assert holdings.is_cash is False

    def test_is_security(self):
        holdings = HoldingsFactory.build()
        assert holdings.is_security is True

    def test_is_not_security(self):
        holdings = HoldingsFactory.build(
            symbol=Holdings.CASH_SYMBOL, security_id=Holdings.CASH_ID
        )
        assert holdings.is_security is False

    def test_string_representation_cash(self):
        holdings = HoldingsFactory.build(
            symbol=Holdings.CASH_SYMBOL,
            security_id=Holdings.CASH_ID,
            available_cash=50.00,
            locked_cash=25.00,
            cash_balance=75.00,
        )
        assert str(holdings) == "Cash - 50.00 / 25.00 / 75.00"

    def test_string_representation_security(self):
        holdings = HoldingsFactory.build(
            symbol="4AXYZ",
            security_id="ZA4AX000000",
            available_security=10.00,
            locked_security=90.00,
            security_balance=100.00,
        )
        assert str(holdings) == "4AXYZ - 10.00 / 90.00 / 100.00"
