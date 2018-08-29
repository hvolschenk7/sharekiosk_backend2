from factory import DjangoModelFactory, Faker, SubFactory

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
)


class BankFactory(DjangoModelFactory):
    name = "Bank of Evil"

    class Meta:
        model = Bank


class BankAccountFactory(DjangoModelFactory):
    bank_name = SubFactory(BankFactory)

    class Meta:
        model = BankAccount


class NextOfKinFactory(DjangoModelFactory):
    name = f"{Faker('first_name')} {Faker('last_name')}"

    class Meta:
        model = NextOfKin


class ResidentialAddressFactory(DjangoModelFactory):
    line_1 = f"{Faker('street_address')}"

    class Meta:
        model = ResidentialAddress


class PostalAddressFactory(DjangoModelFactory):
    line_1 = f"{Faker('stree_address')}"

    class Meta:
        model = PostalAddress


class ContactFactory(DjangoModelFactory):
    first_name = Faker("first_name")
    last_name = Faker("last_name")
    cell_phone = Faker("phone_number")
    email_address = Faker("free_email")
    next_of_kin = SubFactory(NextOfKinFactory)

    class Meta:
        model = Contact


class IndividualFactory(DjangoModelFactory):
    contact = SubFactory(ContactFactory)
    date_of_birth = "1977-03-17"
    bank_account = SubFactory(BankAccountFactory)
    residential_address = SubFactory(ResidentialAddressFactory)
    postal_address = SubFactory(PostalAddressFactory)

    class Meta:
        model = Individual


class OrganizationFactory(DjangoModelFactory):
    company_name = Faker("company")
    contact = SubFactory(ContactFactory)

    class Meta:
        model = Organization


class IndividualClientFactory(DjangoModelFactory):

    zanibal_id = "1234567890"
    juristic_person_individual = SubFactory(IndividualFactory)

    class Meta:
        model = Client


class OrganizationClientFactory(DjangoModelFactory):

    zanibal_id = "1234567890"
    juristic_person_organization = SubFactory(OrganizationFactory)

    class Meta:
        model = Client
