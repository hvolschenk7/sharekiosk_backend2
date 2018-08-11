import collections
import datetime

import pytest

from ...clients.models import Client
from ...clients.tests.serializers import NestingSerializer
from ...clients.api.serializers import (
    AccountOpenedSerializerMixin,
    NestingSerializerMixin,
    ClientSerializerVersion1,
)


class TestAccountOpenedSerializerMixin:
    def test_validate_accountOpened(self):
        date = datetime.datetime.now()
        timestamp = int(date.timestamp()) * 1000

        serializer = AccountOpenedSerializerMixin()
        assert serializer.validate_accountOpened(timestamp) == date.strftime("%Y-%m-%d")


# class TestBankAccountSerializerV1(TestCase):
#     def setUp(self):
#         self.data = {
#             "bank_name": {"setttlementBankName": "Bank of evil"},
#             "setttlementBankAccountName": "John Doe",
#             "setttlementBankAccountNumber": 1234567890,
#             "setttlementBankAccountSCode": 1234,
#             "setttlementBankBranch": "Hades",
#         }
#
#     def test_create(self):
#
#         serializer = BankAccountSerializerV1(data=self.data)
#         serializer.is_valid(raise_exception=True)
#
#         bank_account = serializer.save()
#         self.assertEqual(str(bank_account.bank_name), "Bank of evil")
#
#     def test_update(self):
#         updated_data = {
#             "bank_name": {
#                 "setttlementBankName": "Another bank of evil",
#             },
#             "setttlementBankAccountName": "Jane Doe",
#             "setttlementBankAccountNumber": 987654321,
#             "setttlementBankAccountSCode": 4321,
#             "setttlementBankBranch": "Hades also",
#         }
#
#         # Create a bank account
#         serializer = BankAccountSerializerV1(data=self.data)
#         serializer.is_valid(raise_exception=True)
#
#         bank_account = serializer.save()
#
#         # Update bank account details
#         serializer = BankAccountSerializerV1(bank_account, data=updated_data)
#         serializer.is_valid(raise_exception=True)
#
#         bank_account = serializer.save()
#         self.assertEqual(str(bank_account.bank_name), "Another bank of evil")
#         self.assertEqual(bank_account.account_holder, "Jane Doe")
#
#     def test_serialization(self):
#         serializer = BankAccountSerializerV1(data=self.data)
#         serializer.is_valid(raise_exception=True)
#
#         bank_account = serializer.save()
#
#         deserializer = BankAccountSerializerV1(bank_account)
#         self.assertEqual(deserializer.data, self.data)


# class TestNextOfKinSerializer(TestCase):
#     def setUp(self):
#
#         self.data = {
#             "nexofKin": "Jane Doe",
#             "nexofKinEmailAddress": "jane.doe@nowhere.com",
#             "nextofKinAddress": "123 Sesame Street",
#             "nextofKinPhone": "0123456789",
#             "nextofKinRelationship": "Wife",
#         }
#
#         self.next_of_kin = models.NextOfKin(
#             name="Jane Doe",
#             phone="+27 83 123 4566",
#             email="john.doe@nowhere.com",
#             address="123 Sesame Street",
#             relationship="Wife",
#         )


class TestNestingSerializerMixin:
    @pytest.fixture
    def flattened_data(self):
        return {
            "nesting_attr_1": "nesting_value_1",
            "nesting_attr_2": "nesting_value_2",
            "nested_attr_1": "nested_value_1",
            "nested_attr_2": "nested_value_2",
        }

    @pytest.fixture
    def nested_data(self):
        return {
            "nesting_attr_1": "nesting_value_1",
            "nesting_attr_2": "nesting_value_2",
            "nested": {
                "nested_attr_1": "nested_value_1",
                "nested_attr_2": "nested_value_2",
            },
        }

    def test_nest_json_data(self, flattened_data):
        serializer = NestingSerializer()
        data = NestingSerializerMixin.nest_json_data(serializer, flattened_data)

        assert "nested" in data.keys()
        assert isinstance(data["nested"], dict)
        assert len(data["nested"]) == 2
        assert data["nested"]["nested_attr_1"] == "nested_value_1"

    def test_nest_json_data_prune(self, flattened_data):
        serializer = NestingSerializer()
        data = NestingSerializerMixin.nest_json_data(
            serializer, flattened_data, prune_data=True
        )
        assert len(flattened_data) < len(data)

    def test_flatten_json_data(self, nested_data):
        serializer = NestingSerializer()
        data = serializer.flatten_json_data(nested_data)

        assert "nested" not in data.keys()
        assert len(data) == 4
        assert data["nested_attr_1"] == "nested_value_1"

    def test_flatten_json_data_prefix(self, nested_data):
        serializer = NestingSerializer()
        data = serializer.flatten_json_data(nested_data, root_prefix="root")

        assert data["root-nesting_attr_1"] == "nesting_value_1"
        assert data["nested-nested_attr_1"] == "nested_value_1"

    def test_to_internal_value(self, flattened_data, nested_data):
        serializer = NestingSerializer(data=flattened_data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        assert data == nested_data

    def test_to_representation(self, flattened_data):
        NestedModel = collections.namedtuple(
            "NestedModel", "nested_attr_1 nested_attr_2"
        )
        NestingModel = collections.namedtuple(
            "NestingModel", "nesting_attr_1 nesting_attr_2 nested"
        )

        nested_instance = NestedModel(
            nested_attr_1="nested_value_1", nested_attr_2="nested_value_2"
        )

        nesting_instance = NestingModel(
            nesting_attr_1="nesting_value_1",
            nesting_attr_2="nesting_value_2",
            nested=nested_instance,
        )
        serializer = NestingSerializer(nesting_instance)
        data = serializer.data

        assert data == flattened_data


class TestClientSerializerVersion1:
    def test_set_client_type_individual(self):

        serializer = ClientSerializerVersion1()

        assert "juristic_person_individual" in serializer.fields.keys()
        assert "juristic_person_organization" in serializer.fields.keys()

        serializer.set_client_type({"partnerType": Client.INDIVIDUAL.id})
        assert "juristic_person_individual" in serializer.fields.keys()
        assert "juristic_person_organization" not in serializer.fields.keys()

    def test_set_client_type_organization(self):

        serializer = ClientSerializerVersion1()

        assert "juristic_person_individual" in serializer.fields.keys()
        assert "juristic_person_organization" in serializer.fields.keys()

        serializer.set_client_type({"partnerType": Client.ORGANIZATION.id})
        assert "juristic_person_individual" not in serializer.fields.keys()
        assert "juristic_person_organization" in serializer.fields.keys()

    # @pytest.mark.skip(reason="Need to override implementation of 'create'")
    # @pytest.mark.django_db
    # def test_create(self, zanibal_individual_data_sample):
    #     serializer = ClientSerializerVersion1(data=zanibal_individual_data_sample)
    #     serializer.is_valid(raise_exception=True)
    # client = serializer.save()
    # assert client.first_name == zanibal_individual_data_sample["firstName"]

    # def test_deserialization(self):
    #     serializer = ClientSerializerVersion1(data=sample_individual_data)
    #
    #     valid = serializer.is_valid(raise_exception=True)
    #     validated_data = serializer.validated_data
    #
    #     nested_attr = serializer.data["nested_attr"]
    #     self.assertIsInstance(nested_attr, OrderedDict)
    #     self.assertEqual(len(nested_attr), 2)
    #     self.assertEqual(nested_attr["nested_attr_1"], "nested_value_1")
