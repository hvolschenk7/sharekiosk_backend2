from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from sharekiosk_backend.clients.models import MarketOrder
from sharekiosk_backend.clients.tests.factories import MarketOrderFactory
from ..models import Holdings
from .factories import HoldingsFactory


class TestHoldings:
    def test_is_cash(self):
        holdings = HoldingsFactory.build(symbol=Holdings.CASH_SYMBOL)
        assert holdings.is_cash is True

    def test_is_not_cash(self):
        holdings = HoldingsFactory.build()
        assert holdings.is_cash is False

    def test_is_security(self):
        holdings = HoldingsFactory.build()
        assert holdings.is_security is True

    def test_is_not_security(self):
        holdings = HoldingsFactory.build(symbol=Holdings.CASH_SYMBOL)
        assert holdings.is_security is False

    @pytest.mark.parametrize(
        "broker_getter, getter",
        [
            ("broker_balance", "balance"),
            ("broker_locked", "locked"),
            ("broker_available", "available"),
        ],
    )
    def test_broker_getters_no_new_orders(
        self, proto_client_individual_with_holdings, broker_getter, getter
    ):
        if broker_getter == "broker_locked":
            # Broker locked should be zero
            assert all(
                getattr(holdings, broker_getter) == Decimal(0.00)
                for holdings in proto_client_individual_with_holdings.holdings
            )
        else:
            assert all(
                getattr(holdings, broker_getter) == getattr(holdings, getter)
                for holdings in proto_client_individual_with_holdings.holdings
            )

    @pytest.mark.parametrize(
        "broker_getter, getter",
        [
            ("broker_balance", "balance"),
            ("broker_locked", "locked"),
            ("broker_available", "available"),
        ],
    )
    def test_broker_getters_ignores_cancelled_orders(
        self, proto_client_individual_with_holdings, broker_getter, getter, fee_fixtures
    ):
        now = timezone.now()
        holdings = proto_client_individual_with_holdings.holdings[0]

        MarketOrderFactory.create(  # New sell cancelled
            client=proto_client_individual_with_holdings,
            security_id=holdings.security_id,
            side=MarketOrder.SIDE_CHOICES.sell,
            order_id="abc",
            quantity=25.00,
            price=10.00,
            quantity_filled=Decimal(0.00),
            expire_date=now + timedelta(days=1),
            transact_time=now + timedelta(days=1),
            created=now + timedelta(days=1),
            status=MarketOrder.STATUS_CHOICES.cancelled_pre_submit,
        )

        MarketOrderFactory.create(  # New buy cancelled
            client=proto_client_individual_with_holdings,
            security_id=holdings.security_id,
            side=MarketOrder.SIDE_CHOICES.buy,
            order_id="abc",
            quantity=10.00,
            price=1.00,
            quantity_filled=Decimal(0.00),
            expire_date=now + timedelta(days=1),
            transact_time=now + timedelta(days=1),
            created=now + timedelta(days=1),
            status=MarketOrder.STATUS_CHOICES.cancelled_pre_submit,
        )

        if broker_getter == "broker_locked":
            # Broker locked should be zero
            assert all(
                getattr(holdings, broker_getter) == Decimal(0.00)
                for holdings in proto_client_individual_with_holdings.holdings
            )
        else:
            assert all(
                getattr(holdings, broker_getter) == getattr(holdings, getter)
                for holdings in proto_client_individual_with_holdings.holdings
            )

    def test_broker_getters_new_sell_orders_changes_values(
        self, proto_client_individual_with_holdings, fee_fixtures
    ):
        holdings = proto_client_individual_with_holdings.holdings[0]
        now = timezone.now()

        MarketOrderFactory.create(  # Old sell
            client=proto_client_individual_with_holdings,
            security_id=holdings.security_id,
            side=MarketOrder.SIDE_CHOICES.sell,
            status=MarketOrder.STATUS_CHOICES.new,
            order_id="abc",
            quantity=25.00,
            price=10.00,
            quantity_filled=0,
            expire_date=now + timedelta(days=1),
            transact_time=now - timedelta(days=1),
            created=now - timedelta(days=1),
            start_date=now - timedelta(days=1),
        )

        MarketOrderFactory.create(  # New sell
            client=proto_client_individual_with_holdings,
            security_id=holdings.security_id,
            side=MarketOrder.SIDE_CHOICES.sell,
            status=MarketOrder.STATUS_CHOICES.new,
            order_id="abc",
            quantity=25.00,
            price=10.00,
            quantity_filled=0,
            expire_date=now + timedelta(days=1),
            transact_time=now + timedelta(days=1),
            created=now + timedelta(days=1),
            start_date=now + timedelta(days=1),
        )

        assert holdings.broker_balance == Decimal(100.00)
        assert holdings.broker_locked == Decimal(25.00)
        assert holdings.broker_available == Decimal(25.00)

    def test_broker_getters_new_buy_orders_changes_values(
        self, proto_client_individual_with_holdings, fee_fixtures
    ):
        holdings = proto_client_individual_with_holdings.holdings[0]
        cash_holdings = proto_client_individual_with_holdings.cash_holdings
        now = timezone.now()

        MarketOrderFactory.create(  # Old buy
            client=proto_client_individual_with_holdings,
            security_id=holdings.security_id,
            side=MarketOrder.SIDE_CHOICES.buy,
            status=MarketOrder.STATUS_CHOICES.new,
            order_id="abc",
            quantity=25.00,
            price=1.00,
            quantity_filled=Decimal(0.00),
            expire_date=now + timedelta(days=1),
            transact_time=now - timedelta(days=1),
            created=now - timedelta(days=1),
            start_date=now - timedelta(days=1),
        )

        new_buy = MarketOrderFactory.create(
            client=proto_client_individual_with_holdings,
            security_id=holdings.security_id,
            side=MarketOrder.SIDE_CHOICES.buy,
            status=MarketOrder.STATUS_CHOICES.new,
            order_id="abc",
            quantity=10.00,
            price=1.00,
            quantity_filled=Decimal(0.00),
            expire_date=now + timedelta(days=1),
            transact_time=now + timedelta(days=1),
            created=now + timedelta(days=1),
            start_date=None,
        )

        assert cash_holdings.broker_balance == Decimal(100.00)
        assert cash_holdings.broker_locked == new_buy.trade_value_estimate
        assert (
            cash_holdings.broker_available
            == Decimal(50.00) - new_buy.trade_value_estimate
        )

    def test_string_representation_cash(self):
        holdings = HoldingsFactory.build(
            symbol=Holdings.CASH_SYMBOL,
            available_cash=50.00,
            locked_cash=25.00,
            cash_balance=75.00,
        )
        assert str(holdings) == "Cash - 50.00 / 25.00 / 75.00"

    def test_string_representation_security(self):
        holdings = HoldingsFactory.build(
            symbol="4AXYZ",
            available_security=10.00,
            locked_security=90.00,
            security_balance=100.00,
        )
        assert str(holdings) == "4AXYZ - 10.00 / 90.00 / 100.00"
