from decimal import Decimal
from unittest import mock

import pytest
from django.db import connection
from rest_framework import serializers
from rest_framework.exceptions import ValidationError

from sharekiosk_backend.clients.tests.factories import IndividualClientFactory
from sharekiosk_backend.core.tests.api.factories import DummyModel, DummyModelFactory
from sharekiosk_backend.registry.api.serializers.four_a_x import (
    AccountSerializer4AX,
    PositionSerializer4AX,
    TransactionSerializer4AX,
    BrokerSerializerMixin,
)
from sharekiosk_backend.registry.tests.factories import (
    AccountFactory,
    PositionFactory,
    TransactionFactory,
)


class DummySerializer(BrokerSerializerMixin, serializers.ModelSerializer):
    class Meta:
        model = DummyModel

        fields = (
            "field_a",
            "field_2",
            "field_c",
        )

        field_mappings = {"broker": "firm_id"}


class TestBrokerSerializerMixin:
    def test_to_internal_value_validates_broker_rep_id_exists(self):

        serializer = DummySerializer()
        data = {"firm_id": connection.tenant.registry_id, "field_a": "some_value"}

        ret = serializer._to_internal_value_pre(data)
        assert ret["broker"] == connection.tenant.id

    def test_to_internal_value_broker_rep_id_does_not_match_raises_exception(self):

        serializer = DummySerializer()
        data = {"firm_id": "some_registry_id", "field_a": "some_value"}

        try:
            serializer._to_internal_value_pre(data)
            pytest.fail("Did not raise exception!")
        except ValidationError as e:
            assert "broker_does_not_exist" in str(e.detail)

    def test_validate_broker_rep_id_does_not_match_db_raises_exception(self):
        instance = DummyModelFactory.build()
        data = {
            "firm_id": "some_other_broker",
            "field_a": "some_a",
            "field_2": "some_2",
            "field_c": "some_c",
        }

        serializer = DummySerializer(instance, data=data)
        with mock.patch(
            "sharekiosk_backend.registry.api.serializers.four_a_x.BrokerSerializerMixin._to_internal_value_pre"
        ) as mock_to_internal:

            # We cannot create multiple tenants during testing, so we mock out '_to_internal_value_pre'
            # so that we can avoid an earlier exception that is raised on the tenant existence check.
            mock_to_internal.side_effect = lambda x: x
            try:
                serializer.is_valid(raise_exception=True)
                pytest.fail("Did not raise exception!")

            except ValidationError as e:
                assert "broker_mismatch" in str(e.detail)

    def test_to_representation_injects_broker_rep_id(self):
        instance = DummyModelFactory.build()
        serializer = DummySerializer()

        ret = serializer.to_representation(instance)
        assert ret["firm_id"] == connection.tenant.registry_id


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
        data["account_id"] = "some_account_id"

        try:
            check_serializer = PositionSerializer4AX(data=data)
            check_serializer.is_valid(raise_exception=True)
        except ValidationError as e:
            assert all(
                msg in str(e.detail) for msg in ["some_account_id", "does_not_exist"]
            )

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
