import uuid as uuid
from datetime import datetime

import factory
from factory import DjangoModelFactory, SubFactory, django, Faker as Factory_Faker
from faker import Faker as Faker
from faker_e164.providers import E164Provider

from ...users.admin import User
from ...clients.models import (
    Client,
    Contact,
    Individual,
    Company,
    BankAccount,
    Bank,
    AlternateContact,
    ResidentialAddress,
    PostalAddress,
    ClientGroup,
    IdentifierType,
    DocumentType,
    Document,
    Trust,
)

Factory_Faker.add_provider(E164Provider)
fake = Faker()


class UserFactory(DjangoModelFactory):
    username = factory.LazyAttribute(
        lambda p: "{}_{}".format(fake.first_name(), fake.last_name())
    )
    password = Factory_Faker("password")

    class Meta:
        model = User


class BankFactory(DjangoModelFactory):
    name = Factory_Faker("company")

    class Meta:
        model = Bank


class BankAccountFactory(DjangoModelFactory):
    bank_name = SubFactory(BankFactory)

    class Meta:
        model = BankAccount


class DocumentTypeFactory(DjangoModelFactory):
    type = Factory_Faker("pystr", max_chars=20)

    class Meta:
        model = DocumentType


class AlternateContactFactory(DjangoModelFactory):
    name = factory.LazyAttribute(
        lambda p: "{} {}".format(fake.first_name(), fake.last_name())
    )

    class Meta:
        model = AlternateContact


class ResidentialAddressFactory(DjangoModelFactory):
    line_1 = Factory_Faker("street_address")

    class Meta:
        model = ResidentialAddress


class PostalAddressFactory(DjangoModelFactory):
    line_1 = Factory_Faker("street_address")

    class Meta:
        model = PostalAddress


class ContactFactory(DjangoModelFactory):
    first_name = Factory_Faker("first_name")
    last_name = Factory_Faker("last_name")
    cell_phone = Factory_Faker("e164")
    email_address = Factory_Faker("free_email")
    alternate_contact = SubFactory(AlternateContactFactory)

    class Meta:
        model = Contact


class ClientGroupFactory(DjangoModelFactory):
    name = Factory_Faker("pystr", max_chars=20)

    class Meta:
        model = ClientGroup


class IdentifierTypeFactory(DjangoModelFactory):
    type = "identity document"

    class Meta:
        model = IdentifierType


class IndividualFactory(DjangoModelFactory):
    date_of_birth = datetime.strptime("1977-03-17", "%Y-%m-%d").date()
    identifier = Factory_Faker("pystr", max_chars=10)
    tax_number = Factory_Faker("pystr", max_chars=20)
    bank_account = SubFactory(BankAccountFactory)
    residential_address = SubFactory(ResidentialAddressFactory)
    postal_address = SubFactory(PostalAddressFactory)
    identifier_type = SubFactory(IdentifierTypeFactory)
    contact = SubFactory(ContactFactory)

    class Meta:
        model = Individual


class DocumentFactory(DjangoModelFactory):

    type = SubFactory(DocumentTypeFactory)
    file = django.FileField(filename=f"{Factory_Faker('word')}_file.pdf")
    juristic_person_individual = SubFactory(IndividualFactory)

    class Meta:
        model = Document


class CompanyFactory(DjangoModelFactory):
    name = Factory_Faker("company")
    tax_number = Factory_Faker("pystr", max_chars=20)
    registration_number = Factory_Faker("pystr", max_chars=20)
    bank_account = SubFactory(BankAccountFactory)
    residential_address = SubFactory(ResidentialAddressFactory)
    postal_address = SubFactory(PostalAddressFactory)
    contact = SubFactory(ContactFactory)

    class Meta:
        model = Company


class TrustFactory(DjangoModelFactory):
    name = Factory_Faker("company")
    tax_number = Factory_Faker("pystr", max_chars=20)
    trust_number = Factory_Faker("pystr", max_chars=20)
    bank_account = SubFactory(BankAccountFactory)
    residential_address = SubFactory(ResidentialAddressFactory)
    postal_address = SubFactory(PostalAddressFactory)
    contact = SubFactory(ContactFactory)

    class Meta:
        model = Trust


class IndividualClientFactory(DjangoModelFactory):

    uuid = uuid.uuid4()
    user = SubFactory(UserFactory)
    zanibal_id = Factory_Faker("pyint")
    zanibal_client_number = Factory_Faker("pystr", max_chars=10)
    client_id = Factory_Faker("pyint")
    account_id = Factory_Faker("pyint")
    juristic_person_individual = SubFactory(IndividualFactory)
    client_group = SubFactory(ClientGroupFactory)
    dwt_exemption_code = None
    dwt_percentage = 20

    class Meta:
        model = Client


class CompanyClientFactory(DjangoModelFactory):

    uuid = uuid.uuid4()
    user = SubFactory(UserFactory)
    zanibal_id = Factory_Faker("pyint")
    zanibal_client_number = Factory_Faker("pystr", max_chars=10)
    client_id = Factory_Faker("pyint")
    account_id = Factory_Faker("pyint")
    juristic_person_company = SubFactory(CompanyFactory)
    client_group = SubFactory(ClientGroupFactory)
    dwt_exemption_code = "64F(a)"
    dwt_percentage = 0

    class Meta:
        model = Client


class TrustClientFactory(DjangoModelFactory):

    uuid = uuid.uuid4()
    user = SubFactory(UserFactory)
    zanibal_id = Factory_Faker("pyint")
    zanibal_client_number = Factory_Faker("pystr", max_chars=10)
    client_id = Factory_Faker("pyint")
    account_id = Factory_Faker("pyint")
    juristic_person_trust = SubFactory(TrustFactory)
    client_group = SubFactory(ClientGroupFactory)
    dwt_exemption_code = "64F(a)"
    dwt_percentage = 0

    class Meta:
        model = Client
