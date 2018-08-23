import datetime

import pytest
from rest_framework.exceptions import ValidationError

from ...models import Client
from ...api.serializers import (
    AccountOpenedSerializerMixin,
    ClientSerializerVersion1,
    BankAccountSerializerV1,
    ContactSerializerV1,
    IndividualSerializerV1,
)


class TestAccountOpenedSerializerMixin:
    def test_validate_accountOpened(self):
        date = datetime.datetime.now()
        timestamp = int(date.timestamp()) * 1000

        serializer = AccountOpenedSerializerMixin()
        assert serializer.validate_accountOpened(timestamp) == date.strftime("%Y-%m-%d")


class TestBankAccountSerializerV1:
    @pytest.mark.django_db
    def test_validate_account_from_label(self, zanibal_individual_data_sample):
        serializer = BankAccountSerializerV1(data=zanibal_individual_data_sample)
        serializer.is_valid(raise_exception=True)

        attrs = serializer.validated_data
        del attrs["account_holder"]

        attrs = serializer.validate(attrs)

        assert attrs["account_holder"] == "JOHN D DOE"

    @pytest.mark.django_db
    def test_validate_account_from_names(self, zanibal_individual_data_sample):
        del zanibal_individual_data_sample["label"]
        serializer = BankAccountSerializerV1(data=zanibal_individual_data_sample)
        serializer.is_valid(raise_exception=True)

        attrs = serializer.validated_data
        del attrs["account_holder"]

        attrs = serializer.validate(attrs)

        assert attrs["account_holder"] == "John Doe"


class TestContactSerializerV1:
    @pytest.mark.django_db
    def test_validate_secondary_email_address(self, zanibal_individual_data_sample):
        zanibal_individual_data_sample["emailAddress2"] = "test_email@nowhere.com"
        zanibal_individual_data_sample[
            "emailAddress1"
        ] = ContactSerializerV1.EMAIL_PLACEHOLDER

        serializer = ContactSerializerV1(data=zanibal_individual_data_sample)
        serializer.is_valid(raise_exception=True)

        attrs = serializer.validated_data
        attrs = serializer.validate(attrs)

        assert attrs["email_address"] == "test_email@nowhere.com"

    @pytest.mark.django_db
    def test_validate_secondary_email_address_no_fallback(
        self, zanibal_individual_data_sample
    ):
        with pytest.raises(ValidationError):
            zanibal_individual_data_sample[
                "emailAddress1"
            ] = ContactSerializerV1.EMAIL_PLACEHOLDER

            serializer = ContactSerializerV1(data=zanibal_individual_data_sample)
            serializer.is_valid(raise_exception=True)

            attrs = serializer.validated_data
            serializer.validate(attrs)

    def test_validate_phone_number(self, zanibal_individual_data_sample):
        serializer = ContactSerializerV1()

        assert serializer.validate_cellPhone("0831234567") == "+27 83 123 4567"
        assert serializer.validate_cellPhone("(012)1234567") == "+27 12 123 4567"
        assert serializer.validate_cellPhone("+1 555 1234567") == "+1 555-123-4567"

        assert serializer.validate_cellPhone("") == ""


class TestIndividualSerializerV1:
    def test_validate_accountOpened(self):
        date = datetime.datetime.now()
        timestamp = int(date.timestamp()) * 1000

        serializer = IndividualSerializerV1()
        assert serializer.validate_birthDate(timestamp) == date.strftime("%Y-%m-%d")


class TestClientSerializerVersion1:
    def test_set_client_type_individual(self):

        serializer = ClientSerializerVersion1()

        assert "juristic_person_individual" in serializer.fields.keys()
        assert "juristic_person_organization" in serializer.fields.keys()

        serializer.set_client_type({"partnerType": Client.INDIVIDUAL})
        assert "juristic_person_individual" in serializer.fields.keys()
        assert "juristic_person_organization" not in serializer.fields.keys()

    def test_set_client_type_organization(self):

        serializer = ClientSerializerVersion1()

        assert "juristic_person_individual" in serializer.fields.keys()
        assert "juristic_person_organization" in serializer.fields.keys()

        serializer.set_client_type({"partnerType": Client.ORGANIZATION})
        assert "juristic_person_individual" not in serializer.fields.keys()
        assert "juristic_person_organization" in serializer.fields.keys()

    @pytest.mark.django_db
    def test_deserialization(self, zanibal_individual_data_sample):

        serializer = ClientSerializerVersion1(data=zanibal_individual_data_sample)

        serializer.is_valid(raise_exception=True)
        validated_data = serializer.validated_data

        # Do a few spot checks
        assert (
            validated_data["user"]["username"]
            == zanibal_individual_data_sample["portalUserName"]
        )
        assert (
            validated_data["juristic_person_individual"]["bank_account"]["bank_name"][
                "name"
            ]
            == zanibal_individual_data_sample["setttlementBankName"]
        )
