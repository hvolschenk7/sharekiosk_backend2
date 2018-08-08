from factory import DjangoModelFactory, Faker, SubFactory

from ...clients.models import Client, Contact, Individual, Organization


class ContactFactory(DjangoModelFactory):
    first_name = Faker("first_name")
    last_name = Faker("last_name")

    class Meta:
        model = Contact


class IndividualFactory(DjangoModelFactory):
    contact = SubFactory(ContactFactory)

    class Meta:
        model = Individual


class OrganizationFactory(DjangoModelFactory):
    company_name = Faker("company")
    contact = SubFactory(ContactFactory)

    class Meta:
        model = Organization


class ClientFactory(DjangoModelFactory):

    juristic_person_individual = SubFactory(IndividualFactory)

    class Meta:
        model = Client
