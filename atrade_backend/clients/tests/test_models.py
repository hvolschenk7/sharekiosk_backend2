import pytest
from django.test import TestCase

from ..models import Client, Individual, Organization, JuristicPerson

pytestmark = pytest.mark.django_db


class TestClientModel(TestCase):
    @pytest.mark.skip(reason="Pending view implementations")
    def test_client_get_absolute_url(self):
        client = Client()
        assert client.get_absolute_url() == f"/clients/{client.id}/"

    @pytest.mark.skip(reason="Figure out how to do with Factoryboy")
    def test_get_short_name(self):
        client = Client.objects.create(client_type=Client.INDIVIDUAL)
        contact = Individual.objects.create(
            for_client=client, first_name="John", last_name="Doe"
        )
        client.client_contact.set([contact], bulk=False)
        self.assertEqual(client.get_short_name(), "John")

    # def test_get_short_name_organization(self):
    #     client = Client(client_type=Client.ORGANIZATION)
    #     company = ClientCompanyDetails(for_client=client, company_name="ACME (Pty) Ltd")
    #     self.assertEqual(client.get_short_name(), "ACME (Pty) Ltd")
    #
    # def test_get_full_name(self):
    #     client = Client(client_type=Client.INDIVIDUAL)
    #     contact = Individual(for_client=client, first_name="John", last_name="Doe")
    #     self.assertEqual(client.get_full_name(), "John Doe")
    #
    # def test_get_full_name_organization(self):
    #     client = Client(client_type=Client.ORGANIZATION)
    #     company = ClientCompanyDetails(for_client=client, company_name="ACME (Pty) Ltd")
    #     self.assertEqual(client.get_full_name(), "ACME (Pty) Ltd")


class OrganizationModel(object):
    pass


class TestOrganizationModel(TestCase):
    def test_get_short_name(self):
        company = Organization(company_name="ACME (Pty) Ltd")

        self.assertEqual(company.get_short_name(), "ACME (Pty) Ltd")

    def test_get_short_name_none(self):
        company = Organization()

        self.assertEqual(company.get_short_name(), JuristicPerson.DEFAULT_NAME)

    def test_get_full_name(self):
        company = Organization(company_name="ACME (Pty) Ltd")

        self.assertEqual(company.get_full_name(), "ACME (Pty) Ltd")

    def test_get_full_name_none(self):
        company = Organization()

        self.assertEqual(company.get_full_name(), JuristicPerson.DEFAULT_NAME)


class TestIndividualtModel(TestCase):
    def test_get_short_name(self):
        contact = Individual(first_name="John")

        self.assertEqual(contact.get_short_name(), "John")

    def test_get_short_name_none(self):
        contact = Individual()

        self.assertEqual(contact.get_short_name(), JuristicPerson.DEFAULT_NAME)

    def test_get_full_name(self):
        contact = Individual(first_name="John", last_name="Doe")

        self.assertEqual(contact.get_full_name(), "John Doe")

    def test_get_full_name_none(self):
        contact = Individual()

        self.assertEqual(contact.get_full_name(), JuristicPerson.DEFAULT_NAME)
