import collections
import datetime

import pytest
from django.test import TestCase

from ...clients.models import Client
from ...clients.tests import factories
from ...clients.tests.serializers import NestingSerializer
from ...clients.api.serializers import (
    AccountOpenedSerializerMixin,
    NestingSerializerMixin,
    ClientSerializerVersion1,
)


class TestAccountOpenedSerializerMixin(TestCase):
    def test_validate_accountOpened(self):
        date = datetime.datetime.now()
        timestamp = int(date.timestamp()) * 1000

        serializer = AccountOpenedSerializerMixin()
        self.assertEqual(
            serializer.validate_accountOpened(timestamp), date.strftime("%Y-%m-%d")
        )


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


class TestNestingSerializerMixin(TestCase):
    def setUp(self):
        self.flattened_data = {
            "nesting_attr_1": "nesting_value_1",
            "nesting_attr_2": "nesting_value_2",
            "nested_attr_1": "nested_value_1",
            "nested_attr_2": "nested_value_2",
        }

        self.nested_data = {
            "nesting_attr_1": "nesting_value_1",
            "nesting_attr_2": "nesting_value_2",
            "nested": {
                "nested_attr_1": "nested_value_1",
                "nested_attr_2": "nested_value_2",
            },
        }

    def test_nest_json_data(self):
        serializer = NestingSerializer()
        nested_data = NestingSerializerMixin.nest_json_data(
            serializer, self.flattened_data
        )

        self.assertIn("nested", nested_data.keys())
        self.assertIsInstance(nested_data["nested"], dict)
        self.assertEqual(len(nested_data["nested"]), 2)
        self.assertEqual(nested_data["nested"]["nested_attr_1"], "nested_value_1")

    def test_nest_json_data_prune(self):
        serializer = NestingSerializer()
        nested_data = NestingSerializerMixin.nest_json_data(
            serializer, self.flattened_data, prune_data=True
        )
        self.assertLess(len(self.flattened_data), len(nested_data))

    def test_flatten_json_data(self):
        serializer = NestingSerializer()
        flattened_data = serializer.flatten_json_data(self.nested_data)

        self.assertNotIn("nested", flattened_data.keys())
        self.assertEqual(len(flattened_data), 4)
        self.assertEqual(flattened_data["nested_attr_1"], "nested_value_1")

    def test_flatten_json_data_prefix(self):
        serializer = NestingSerializer()
        flattened_data = serializer.flatten_json_data(
            self.nested_data, root_prefix="root"
        )

        self.assertEqual(flattened_data["root-nesting_attr_1"], "nesting_value_1")
        self.assertEqual(flattened_data["nested-nested_attr_1"], "nested_value_1")

    def test_to_internal_value(self):
        serializer = NestingSerializer(data=self.flattened_data)
        serializer.is_valid(raise_exception=True)
        nested_data = serializer.validated_data

        self.assertEqual(nested_data, self.nested_data)

    def test_to_representation(self):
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
        flattened_data = serializer.data

        self.assertEqual(flattened_data, self.flattened_data)


class TestClientSerializerVersion1(TestCase):
    def setUp(self):
        self.individual_data = factories.sample_individual_data

    def test_set_client_type(self):

        data = {"partnerType": Client.INDIVIDUAL}
        serializer = ClientSerializerVersion1()

        self.assertIn("juristic_person_organization", serializer.fields.keys())
        serializer.set_client_type(data)
        self.assertNotIn("juristic_person_organization", serializer.fields.keys())

    @pytest.mark.skip(reason="Need to override implementation of 'create'")
    def test_create(self):
        serializer = ClientSerializerVersion1(data=self.individual_data)
        serializer.is_valid(raise_exception=True)

        client = serializer.save()
        self.assertEqual(client.first_name, self.individual_data["firstName"])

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
