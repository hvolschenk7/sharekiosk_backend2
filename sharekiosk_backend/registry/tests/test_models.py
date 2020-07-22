from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from sharekiosk_backend.clients.models import MarketOrder
from sharekiosk_backend.clients.tests.factories import (
    MarketOrderFactory,
    IndividualClientFactory,
)
from .factories import AccountFactory, PositionFactory, TransactionFactory
from ..models import Transaction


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
        self, client_individual_with_account_and_positions, broker_getter, getter
    ):
        account = client_individual_with_account_and_positions.account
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
    @pytest.mark.django_db
    def test_broker_getters_ignores_cancelled_orders(
        self,
        client_individual_with_account_and_positions,
        broker_getter,
        getter,
        fee_fixtures,
        request,
    ):
        now = timezone.now()
        account = client_individual_with_account_and_positions.account

        sell = MarketOrderFactory.create(  # New sell cancelled
            account=account,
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

        request.addfinalizer(sell.delete)

        buy = MarketOrderFactory.create(  # New buy cancelled
            account=account,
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

        request.addfinalizer(buy.delete)

        if broker_getter == "broker_locked":
            # Broker locked should be zero
            assert getattr(account, broker_getter) == Decimal(0.00)
        else:
            assert getattr(account, broker_getter) == getattr(account, getter)

    @pytest.mark.django_db
    def test_broker_getters_new_sell_orders_does_not_change_values(
        self, client_individual_with_account_and_positions, fee_fixtures, request
    ):
        now = timezone.now()
        account = client_individual_with_account_and_positions.account

        old_sell = MarketOrderFactory.create(  # Old sell
            account=account,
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

        request.addfinalizer(old_sell.delete)

        new_sell = MarketOrderFactory.create(  # New sell
            account=account,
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

        request.addfinalizer(new_sell.delete)

        assert account.broker_balance == Decimal(100.00)
        assert account.broker_locked == Decimal(0.00)
        assert account.broker_available == Decimal(50.00)

    @pytest.mark.django_db
    def test_broker_getters_new_buy_orders_changes_values(
        self, client_individual_with_account_and_positions, fee_fixtures, request
    ):
        account = client_individual_with_account_and_positions.account
        now = timezone.now()

        old_buy = MarketOrderFactory.create(  # Old buy
            account=account,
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

        request.addfinalizer(old_buy.delete)

        new_buy = MarketOrderFactory.create(
            account=account,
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

        request.addfinalizer(new_buy.delete)

        assert account.broker_balance == Decimal(100.00)
        assert account.broker_locked == new_buy.trade_value_estimate
        assert account.broker_available == Decimal(50.00) - new_buy.trade_value_estimate

    @pytest.mark.django_db
    def test_save_invalidates_cached_client_account_id(self, request):
        client = IndividualClientFactory.create()
        assert client.account_id is None

        account = AccountFactory.create(client=client)
        request.addfinalizer(client.delete)
        request.addfinalizer(account.delete)

        assert client.account_id == account.id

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
        self, client_individual_with_account_and_positions, broker_getter, getter
    ):
        if broker_getter == "broker_locked":
            # Broker locked should be zero
            assert all(
                getattr(positions, broker_getter) == Decimal(0.00)
                for positions in client_individual_with_account_and_positions.positions
            )
        else:
            assert all(
                getattr(positions, broker_getter) == getattr(positions, getter)
                for positions in client_individual_with_account_and_positions.positions
            )

    @pytest.mark.parametrize(
        "broker_getter, getter",
        [
            ("broker_balance", "balance"),
            ("broker_locked", "locked"),
            ("broker_available", "available"),
        ],
    )
    @pytest.mark.django_db
    def test_broker_getters_ignores_cancelled_orders(
        self,
        client_individual_with_account_and_positions,
        broker_getter,
        getter,
        fee_fixtures,
        request,
    ):
        now = timezone.now()
        account = client_individual_with_account_and_positions.account
        position = account.positions.first()

        cancelled_sell = MarketOrderFactory.create(  # New sell cancelled
            account=account,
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

        request.addfinalizer(cancelled_sell.delete)

        cancelled_buy = MarketOrderFactory.create(  # New buy cancelled
            account=account,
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

        request.addfinalizer(cancelled_buy.delete)

        if broker_getter == "broker_locked":
            # Broker locked should be zero
            assert all(
                getattr(positions, broker_getter) == Decimal(0.00)
                for positions in account.positions.all()
            )
        else:
            assert all(
                getattr(positions, broker_getter) == getattr(positions, getter)
                for positions in account.positions.all()
            )

    @pytest.mark.django_db
    def test_broker_getters_new_sell_orders_changes_values(
        self, client_individual_with_account_and_positions, fee_fixtures, request
    ):
        now = timezone.now()
        account = client_individual_with_account_and_positions.account
        position = account.positions.first()

        old_sell = MarketOrderFactory.create(  # Old sell
            account=account,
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

        request.addfinalizer(old_sell.delete)

        new_sell = MarketOrderFactory.create(  # New sell
            account=account,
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

        request.addfinalizer(new_sell.delete)

        assert position.broker_balance == Decimal(100.00)
        assert position.broker_locked == Decimal(25.00)
        assert position.broker_available == Decimal(25.00)

    @pytest.mark.django_db
    def test_broker_getters_new_buy_orders_does_not_change_values(
        self, client_individual_with_account_and_positions, fee_fixtures, request
    ):
        now = timezone.now()
        account = client_individual_with_account_and_positions.account
        position = account.positions.first()

        old_buy = MarketOrderFactory.create(  # Old buy
            account=account,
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

        request.addfinalizer(old_buy.delete)

        new_buy = MarketOrderFactory.create(  # New buy
            account=account,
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

        request.addfinalizer(new_buy.delete)

        assert position.broker_balance == Decimal(100.00)
        assert position.broker_locked == Decimal(0.00)
        assert position.broker_available == Decimal(50.00)

    def test_string_representation(self):
        positions = PositionFactory.build(
            symbol="4AXYZ", available=10.00, locked=90.00, balance=100.00
        )
        assert str(positions) == "4AXYZ - 10.00 / 90.00 / 100.00"


class TestTransaction:
    @pytest.mark.parametrize(
        "subtype", [subtype[0] for subtype in Transaction.COMMISSION_SUBTYPE_CHOICES]
    )
    def test_get_description_only_returns_subtype_text_for_trade_types(self, subtype):
        t = TransactionFactory.build(
            type=Transaction.TYPE_CHOICES.commission_pay, subtype=subtype
        )

        assert t.get_description(t.type, t.subtype) == str(
            Transaction.COMMISSION_SUBTYPE_CHOICES[subtype]
        )
