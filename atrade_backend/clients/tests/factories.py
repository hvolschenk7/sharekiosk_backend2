import uuid as uuid
from factory import DjangoModelFactory, Faker, SubFactory
from faker_e164.providers import E164Provider

from ...clients.models import (
    Client,
    Contact,
    Individual,
    Organization,
    BankAccount,
    Bank,
    NextOfKin,
    ResidentialAddress,
    PostalAddress,
    ClientGroup, IdentifierType, JuristicPersonType)

Faker.add_provider(E164Provider)


class BankFactory(DjangoModelFactory):
    name = Faker("company")

    class Meta:
        model = Bank


class BankAccountFactory(DjangoModelFactory):
    bank_name = SubFactory(BankFactory)

    class Meta:
        model = BankAccount


class JuristicPersonTypeFactory(DjangoModelFactory):
    name = f"Test type"

    class Meta:
        model = JuristicPersonType


class NextOfKinFactory(DjangoModelFactory):
    name = f"{Faker('first_name')} {Faker('last_name')}"

    class Meta:
        model = NextOfKin


class ResidentialAddressFactory(DjangoModelFactory):
    line_1 = Faker("street_address")

    class Meta:
        model = ResidentialAddress


class PostalAddressFactory(DjangoModelFactory):
    line_1 = Faker("street_address")

    class Meta:
        model = PostalAddress


class ContactFactory(DjangoModelFactory):
    first_name = Faker("first_name")
    last_name = Faker("last_name")
    cell_phone = Faker("e164")
    email_address = Faker("free_email")
    next_of_kin = SubFactory(NextOfKinFactory)

    class Meta:
        model = Contact


class ClientGroupFactory(DjangoModelFactory):
    name = Faker("word")

    class Meta:
        model = ClientGroup


class IdentifierTypeFactory(DjangoModelFactory):

    class Meta:
        model = IdentifierType


class IndividualFactory(DjangoModelFactory):
    date_of_birth = "1977-03-17"
    bank_account = SubFactory(BankAccountFactory)
    residential_address = SubFactory(ResidentialAddressFactory)
    postal_address = SubFactory(PostalAddressFactory)
    identifier_type = SubFactory(IdentifierTypeFactory)
    contact = SubFactory(ContactFactory),

    class Meta:
        model = Individual


class OrganizationFactory(DjangoModelFactory):
    company_name = Faker("company")
    bank_account = SubFactory(BankAccountFactory),
    residential_address = SubFactory(ResidentialAddressFactory),
    postal_address = SubFactory(PostalAddressFactory),
    contact = SubFactory(ContactFactory),

    class Meta:
        model = Organization


class IndividualClientFactory(DjangoModelFactory):

    uuid = uuid.uuid4()
    zanibal_id = "1234567890"
    juristic_person_individual = SubFactory(IndividualFactory)
    client_group = SubFactory(ClientGroupFactory)
    dwt_exemption_code = None
    dwt_percentage = 20

    class Meta:
        model = Client


class OrganizationClientFactory(DjangoModelFactory):

    uuid = uuid.uuid4()
    zanibal_id = "1234567890"
    juristic_person_organization = SubFactory(OrganizationFactory)
    client_group = SubFactory(ClientGroupFactory)
    dwt_exemption_code = "64F(a)"
    dwt_percentage = 0

    class Meta:
        model = Client
