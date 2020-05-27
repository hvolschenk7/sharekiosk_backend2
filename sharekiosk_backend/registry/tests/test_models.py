from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from sharekiosk_backend.clients.models import MarketOrder
from sharekiosk_backend.clients.tests.factories import MarketOrderFactory
from .factories import AccountFactory, PositionFactory


class TestAccount:
    @pytest.mark.parametrize(
        "broker_getter, getter",
        [
            ("broker_balance", "balance"),
            ("broker_locked", "locked"),
            ("broker_available", "available"),
        ],
    )
    def test_broker_getters_no_new_orders(
        self, individual_client_with_account_and_positions, broker_getter, getter
    ):
        account = individual_client_with_account_and_positions.account
        if broker_getter == "broker_locked":
            # Broker locked should be zero
            assert getattr(account, broker_getter) == Decimal(0.00)
        else:
            assert getattr(account, broker_getter) == getattr(account, getter)

    @pytest.mark.parametrize(
        "broker_getter, getter",
        [
            ("broker_balance", "balance"),
            ("broker_locked", "locked"),
            ("broker_available", "available"),
        ],
    )
    def test_broker_getters_ignores_cancelled_orders(
        self,
        individual_client_with_account_and_positions,
        broker_getter,
        getter,
        fee_fixtures,
    ):
        now = timezone.now()
        account = individual_client_with_account_and_positions.account

        MarketOrderFactory.create(  # New sell cancelled
            client=individual_client_with_account_and_positions,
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
            client=individual_client_with_account_and_positions,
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
            assert getattr(account, broker_getter) == Decimal(0.00)
        else:
            assert getattr(account, broker_getter) == getattr(account, getter)

    def test_broker_getters_new_sell_orders_does_not_change_values(
        self, individual_client_with_account_and_positions, fee_fixtures
    ):
        account = individual_client_with_account_and_positions.account
        now = timezone.now()

        MarketOrderFactory.create(  # Old sell
            client=individual_client_with_account_and_positions,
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
            client=individual_client_with_account_and_positions,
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

        assert account.broker_balance == Decimal(100.00)
        assert account.broker_locked == Decimal(0.00)
        assert account.broker_available == Decimal(50.00)

    def test_broker_getters_new_buy_orders_changes_values(
        self, individual_client_with_account_and_positions, fee_fixtures
    ):
        account = individual_client_with_account_and_positions.account
        now = timezone.now()

        MarketOrderFactory.create(  # Old buy
            client=individual_client_with_account_and_positions,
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
            client=individual_client_with_account_and_positions,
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

        assert account.broker_balance == Decimal(100.00)
        assert account.broker_locked == new_buy.trade_value_estimate
        assert account.broker_available == Decimal(50.00) - new_buy.trade_value_estimate

    def test_string_representation(self):
        account = AccountFactory.build(available=50.00, locked=25.00, balance=75.00)
        assert str(account) == "Cash - 50.00 / 25.00 / 75.00"


class TestPosition:
    @pytest.mark.parametrize(
        "broker_getter, getter",
        [
            ("broker_balance", "balance"),
            ("broker_locked", "locked"),
            ("broker_available", "available"),
        ],
    )
    def test_broker_getters_no_new_orders(
        self, individual_client_with_account_and_positions, broker_getter, getter
    ):
        if broker_getter == "broker_locked":
            # Broker locked should be zero
            assert all(
                getattr(positions, broker_getter) == Decimal(0.00)
                for positions in individual_client_with_account_and_positions.positions
            )
        else:
            assert all(
                getattr(positions, broker_getter) == getattr(positions, getter)
                for positions in individual_client_with_account_and_positions.positions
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
        self,
        individual_client_with_account_and_positions,
        broker_getter,
        getter,
        fee_fixtures,
    ):
        now = timezone.now()
        position = individual_client_with_account_and_positions.positions[0]

        MarketOrderFactory.create(  # New sell cancelled
            client=individual_client_with_account_and_positions,
            security_id=position.security_id,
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
            client=individual_client_with_account_and_positions,
            security_id=position.security_id,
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
                getattr(positions, broker_getter) == Decimal(0.00)
                for positions in individual_client_with_account_and_positions.positions
            )
        else:
            assert all(
                getattr(positions, broker_getter) == getattr(positions, getter)
                for positions in individual_client_with_account_and_positions.positions
            )

    def test_broker_getters_new_sell_orders_changes_values(
        self, individual_client_with_account_and_positions, fee_fixtures
    ):
        position = individual_client_with_account_and_positions.positions[0]
        now = timezone.now()

        MarketOrderFactory.create(  # Old sell
            client=individual_client_with_account_and_positions,
            security_id=position.security_id,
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
            client=individual_client_with_account_and_positions,
            security_id=position.security_id,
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

        assert position.broker_balance == Decimal(100.00)
        assert position.broker_locked == Decimal(25.00)
        assert position.broker_available == Decimal(25.00)

    def test_broker_getters_new_buy_orders_does_not_change_values(
        self, individual_client_with_account_and_positions, fee_fixtures
    ):
        position = individual_client_with_account_and_positions.positions[0]
        now = timezone.now()

        MarketOrderFactory.create(  # Old buy
            client=individual_client_with_account_and_positions,
            security_id=position.security_id,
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

        MarketOrderFactory.create(  # New buy
            client=individual_client_with_account_and_positions,
            security_id=position.security_id,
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

        assert position.broker_balance == Decimal(100.00)
        assert position.broker_locked == Decimal(0.00)
        assert position.broker_available == Decimal(50.00)

    def test_string_representation(self):
        positions = PositionFactory.build(
            symbol="4AXYZ", available=10.00, locked=90.00, balance=100.00
        )
        assert str(positions) == "4AXYZ - 10.00 / 90.00 / 100.00"
