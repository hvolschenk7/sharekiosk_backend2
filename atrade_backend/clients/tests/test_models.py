import pytest
from django.core.exceptions import ValidationError
from django.test import TestCase

from .factories import ClientFactory, OrganizationFactory
from ..models import (
    Address,
    Bank,
    BankAccount,
    Client,
    Contact,
    Individual,
    Organization,
    JuristicPersonModel,
    NextOfKin,
)

pytestmark = pytest.mark.django_db


class TestBankModel(TestCase):
    def test_string_representation(self):
        self.assertEqual(str(Bank(name="Test bank")), "Test bank")


class TestBankAccountModel(TestCase):
    def test_string_representation(self):
        bank = Bank(name="Test bank")
        bank_account = BankAccount(
            bank_name=bank,
            account_holder="John Doe",
            account_number=123,
            branch="Bank of evil",
            branch_code=123,
        )
        self.assertEqual(str(bank_account), "123, John Doe (Test bank)")


class TestAddressModel(TestCase):
    def test_string_representation(self):
        address = Address(
            line_1="123 Sesame Street",
            line_2="",
            city="Old town",
            province=Address.PROVINCE_CHOICES.Gauteng,
            post_code=123,
        )
        self.assertEqual(str(address), "123 Sesame Street, Old town")


class TestContactModel(TestCase):
    def test_get_short_name(self):
        contact = Contact(first_name="John", last_name="Doe")

        self.assertEqual(contact.get_short_name(), "John")

    def test_get_short_name_none(self):
        contact = Contact()

        self.assertEqual(contact.get_short_name(), JuristicPersonModel.DEFAULT_NAME)

    def test_get_full_name(self):
        contact = Contact(first_name="John", last_name="Doe")

        self.assertEqual(contact.get_full_name(), "John Doe")

    def test_get_full_name_partial(self):
        contact = Contact(first_name="John")

        self.assertEqual(contact.get_full_name(), "John")

    def test_get_full_name_none(self):
        contact = Contact()

        self.assertEqual(contact.get_full_name(), JuristicPersonModel.DEFAULT_NAME)

    def test_string_representation(self):
        contact = Contact(first_name="John", last_name="Doe")

        self.assertEqual(str(contact), contact.get_full_name())


class TestNextOfKinModel(TestCase):
    def test_string_representation(self):
        contact = Contact(first_name="John", last_name="Doe")
        nok = NextOfKin(
            for_contact=contact,
            name="Jane Doe",
            phone="+27123456789",
            relationship="Wife",
        )
        self.assertEqual(str(nok), "Jane Doe (Wife)")


class TestIndividualModel(TestCase):
    def test_string_representation(self):
        contact = Contact(first_name="John", last_name="Doe")
        individual = Individual(contact=contact)
        self.assertEqual(str(individual), individual.contact.get_full_name())


class TestOrganizationModel(TestCase):
    def test_get_short_name(self):
        company = Organization(company_name="ACME (Pty) Ltd")

        self.assertEqual(company.get_short_name(), "ACME (Pty) Ltd")

    def test_get_short_name_none(self):
        company = Organization()

        self.assertEqual(company.get_short_name(), JuristicPersonModel.DEFAULT_NAME)

    def test_get_full_name(self):
        company = Organization(company_name="ACME (Pty) Ltd")

        self.assertEqual(company.get_full_name(), "ACME (Pty) Ltd")

    def test_get_full_name_none(self):
        company = Organization()

        self.assertEqual(company.get_full_name(), JuristicPersonModel.DEFAULT_NAME)


class TestClientModel(TestCase):
    @pytest.mark.skip(reason="Pending view implementations")
    def test_client_get_absolute_url(self):

        client = Client()
        assert client.get_absolute_url() == f"/clients/{client.id}/"

    # def test_clean(self):
    #
    #     proto_client = ClientFactory.build()
    #     proto_client.juristic_person_organization = None
    #
    #     self.assertIsNone(proto_client.clean())
    #
    # def test_clean_too_many_juristic_persons(self):
    #     with pytest.raises(ValidationError):
    #
    #         proto_client = ClientFactory.build()
    #         proto_client.juristic_person_organization = OrganizationFactory.build()
    #         proto_client.clean()
    #
    # def test_clean_no_juristic_persons(self):
    #     with pytest.raises(ValidationError):
    #
    #         proto_client = ClientFactory.build()
    #         proto_client.juristic_person_individual = None
    #         proto_client.juristic_person_organization = None
    #
    #         proto_client.clean()

    def test_get_short_name_individual(self):

        proto_client = ClientFactory.build()
        self.assertEqual(
            proto_client.get_short_name(),
            proto_client.juristic_person_individual.contact.first_name,
        )

    def test_get_short_name_organization(self):

        proto_client = ClientFactory.build()
        proto_client.juristic_person_individual = None
        proto_client.juristic_person_organization = OrganizationFactory.build()
        self.assertEqual(
            proto_client.get_short_name(),
            proto_client.juristic_person_organization.company_name,
        )

    def test_get_full_name_individual(self):

        proto_client = ClientFactory.build()
        self.assertEqual(
            proto_client.get_full_name(),
            proto_client.juristic_person_individual.get_full_name(),
        )

    def test_get_full_name_organization(self):

        proto_client = ClientFactory.build()
        proto_client.juristic_person_individual = None
        proto_client.juristic_person_organization = OrganizationFactory.build()
        self.assertEqual(
            proto_client.get_full_name(),
            proto_client.juristic_person_organization.company_name,
        )

    def test_string_representation(self):

        proto_client = ClientFactory.build()
        proto_client.id = 123
        self.assertEqual(
            str(proto_client),
            f"{proto_client.id} - {proto_client.juristic_person_individual.get_full_name()}",
        )

    def test_get_absolute_url(self):
        proto_client = ClientFactory.build()
        proto_client.id = 123
        self.assertEqual(
            proto_client.get_absolute_url(), f"/clients/{proto_client.uuid}/"
        )
