from decimal import Decimal

import pytest
from rest_framework.exceptions import ValidationError

from sharekiosk_backend.clients.tests.factories import IndividualClientFactory
from sharekiosk_backend.registry.api.serializers.four_a_x import (
    AccountSerializer4AX,
    PositionSerializer4AX,
    TransactionSerializer4AX,
)
from sharekiosk_backend.registry.models import Transaction
from sharekiosk_backend.registry.tests.factories import (
    AccountFactory,
    PositionFactory,
    TransactionFactory,
)


class TestAccountSerializer4AX:
    @pytest.mark.django_db
    def test_to_internal_value_pre_quantizes_decimals(self, request):
        account = AccountFactory.create()
        request.addfinalizer(account.client.delete)
        request.addfinalizer(account.delete)

        serializer = AccountSerializer4AX(account)
        data = serializer.data

        # Add some extra decimals that will exceed our internal DB representation
        data["available_cash"] = "1234567890.1234567890"

        ret = serializer._to_internal_value_pre(data=data)

        assert ret["available"] == Decimal("1234567890.123456")

    @pytest.mark.django_db
    def test_to_internal_value_pre_converts_client_id_to_client_pk(self, request):
        account = AccountFactory.create()
        request.addfinalizer(account.client.delete)
        request.addfinalizer(account.delete)

        serializer = AccountSerializer4AX(account)
        data = serializer.data

        ret = serializer._to_internal_value_pre(data=data)

        assert ret["client"] == account.client.id

    @pytest.mark.django_db
    def test_to_internal_value_pre_client_does_not_exist_raises_exception(
        self, request
    ):
        account = AccountFactory.create()
        request.addfinalizer(account.client.delete)
        request.addfinalizer(account.delete)

        serializer = AccountSerializer4AX(account)
        data = serializer.data
        data["security_holder_id"] = "some_client_id"

        try:
            serializer._to_internal_value_pre(data=data)
            pytest.fail("Did not raise exception!")
        except ValidationError as e:
            assert "client_does_not_exist" in str(e.detail)

    def test_to_representation_converts_client_pk_to_client_id(self):
        account = AccountFactory.build()

        serializer = AccountSerializer4AX()
        ret = serializer.to_representation(account)

        assert ret["security_holder_id"] == account.client.client_id

    @pytest.mark.django_db
    def test_validate_client_id_does_not_match_db_raises_exception(self, request):
        account = AccountFactory.create()
        request.addfinalizer(account.client.delete)
        request.addfinalizer(account.delete)

        serializer = AccountSerializer4AX(account)
        data = serializer.data

        other_client = IndividualClientFactory.create()
        request.addfinalizer(other_client.delete)

        data["security_holder_id"] = other_client.client_id

        check_serializer = AccountSerializer4AX(account, data=data)

        try:
            check_serializer.is_valid(raise_exception=True)
            pytest.fail("Did not raise exception!")

        except ValidationError as e:
            assert "client_mismatch" in str(e.detail)


class TestPositionSerializer4AX:
    @pytest.mark.django_db
    def test_to_internal_value_pre_quantizes_decimals(self, request):
        position = PositionFactory.create()
        request.addfinalizer(position.account.delete)
        request.addfinalizer(position.delete)

        serializer = PositionSerializer4AX(position)

        data = serializer.data
        # Add some extra decimals that will exceed our internal DB representation
        data["available_qty"] = "1234567890.1234567890"

        ret = serializer._to_internal_value_pre(data=data)

        assert ret["available"] == Decimal("1234567890.123456")

    @pytest.mark.django_db
    def test_account_does_not_exist_raises_exception(self, request):
        position = PositionFactory.create()
        request.addfinalizer(position.account.delete)
        request.addfinalizer(position.delete)

        serializer = PositionSerializer4AX(position)

        data = serializer.data
        data["account_id"] = -1

        try:
            check_serializer = PositionSerializer4AX(data=data)
            check_serializer.is_valid(raise_exception=True)
        except ValidationError as e:
            assert all(msg in str(e.detail) for msg in ["-1", "does_not_exist"])

    @pytest.mark.django_db
    def test_validate_client_id_does_not_match_db_raises_exception(self, request):
        position = PositionFactory.create()
        request.addfinalizer(position.account.delete)
        request.addfinalizer(position.delete)

        serializer = PositionSerializer4AX(position)
        data = serializer.data

        other_client = IndividualClientFactory.create()
        request.addfinalizer(other_client.delete)

        data["security_holder_id"] = other_client.client_id

        check_serializer = PositionSerializer4AX(position, data=data)

        try:
            check_serializer.is_valid(raise_exception=True)
            pytest.fail("Did not raise exception!")

        except ValidationError as e:
            assert "client_mismatch" in str(e.detail)


class TestTransactionSerializer4AX:
    @pytest.mark.django_db
    def test_to_internal_value_pre_checks_trade_id_and_account_transfer_id(
        self, request
    ):
        transaction = TransactionFactory.create()
        request.addfinalizer(transaction.account.delete)
        request.addfinalizer(transaction.delete)

        serializer = TransactionSerializer4AX(transaction)
        data = serializer.data

        data.pop("trade_id")
        data["account_transfer_id"] = "123"

        ret = serializer.to_internal_value(data)
        assert ret["trade_id"] == "123"

    @pytest.mark.django_db
    def test_to_internal_value_pre_calculates_amount_for_share_transfers(self, request):
        transaction = TransactionFactory.create(
            type=Transaction.TYPE_CHOICES.share_transfer
        )
        request.addfinalizer(transaction.account.delete)
        request.addfinalizer(transaction.delete)

        serializer = TransactionSerializer4AX(transaction)
        data = serializer.data

        data["qty"] = 123
        data["price"] = 4.56
        del data["amount"]

        ret = serializer.to_internal_value(data)
        assert ret["amount"] == Decimal("560.88")

    @pytest.mark.django_db
    def test_to_internal_value_pre_sets_amount_to_zero_if_not_enough_data_available(
        self, request
    ):
        transaction = TransactionFactory.create(
            type=Transaction.TYPE_CHOICES.share_transfer
        )
        request.addfinalizer(transaction.account.delete)
        request.addfinalizer(transaction.delete)

        serializer = TransactionSerializer4AX(transaction)
        data = serializer.data

        data["qty"] = 123
        del data["price"]
        del data["amount"]

        ret = serializer.to_internal_value(data)
        assert ret["amount"] == 0

    @pytest.mark.django_db
    def test_to_internal_value_pre_limits_price_to_2_decimals(self, request):
        transaction = TransactionFactory.create()
        request.addfinalizer(transaction.account.delete)
        request.addfinalizer(transaction.delete)

        serializer = TransactionSerializer4AX(transaction)
        data = serializer.data

        data["price"] = "123.4567890"

        ret = serializer.to_internal_value(data)
        assert ret["price"] == Decimal("123.45")

    @pytest.mark.django_db
    @pytest.mark.parametrize(
        "trans_type", [choice[0] for choice in Transaction.TYPE_CHOICES]
    )
    def test_to_internal_value_pre_removes_unused_subtypes(self, request, trans_type):
        transaction = TransactionFactory.create(type=trans_type)
        request.addfinalizer(transaction.account.delete)
        request.addfinalizer(transaction.delete)

        serializer = TransactionSerializer4AX(transaction)
        data = serializer.data

        ret = serializer.to_internal_value(data)

        if trans_type in [
            Transaction.TYPE_CHOICES.commission_pay,
            Transaction.TYPE_CHOICES.commission_get,
        ]:
            assert "subtype" in ret
        else:
            assert "subtype" not in ret

    @pytest.mark.django_db
    def test_validate_client_id_does_not_match_db_raises_exception(self, request):
        transaction = TransactionFactory.create()
        request.addfinalizer(transaction.account.delete)
        request.addfinalizer(transaction.delete)

        serializer = TransactionSerializer4AX(transaction)
        data = serializer.data

        other_client = IndividualClientFactory.create()
        request.addfinalizer(other_client.delete)

        data["security_holder_id"] = other_client.client_id

        check_serializer = TransactionSerializer4AX(transaction, data=data)

        try:
            check_serializer.is_valid(raise_exception=True)
            pytest.fail("Did not raise exception!")

        except ValidationError as e:
            assert "client_mismatch" in str(e.detail)
