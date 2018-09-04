import uuid as uuid
from factory import DjangoModelFactory, Faker, SubFactory, RelatedFactory
from faker_e164.providers import E164Provider

from ...clients.models import (
    Client,
    Contact,
    Individual,
    Company,
    BankAccount,
    Bank,
    NextOfKin,
    ResidentialAddress,
    PostalAddress,
    ClientGroup,
    IdentifierType,
    JuristicPersonType,
    DocumentType,
    EstateLate)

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
    name = Faker("word")

    class Meta:
        model = JuristicPersonType


class DocumentTypeFactory(DjangoModelFactory):
    type = Faker("word")
    for_client_type = RelatedFactory(JuristicPersonTypeFactory)

    class Meta:
        model = DocumentType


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
    identifier = Faker("pystr", max_chars=10)
    tax_number = Faker("pystr", max_chars=20)
    bank_account = SubFactory(BankAccountFactory)
    residential_address = SubFactory(ResidentialAddressFactory)
    postal_address = SubFactory(PostalAddressFactory)
    identifier_type = SubFactory(IdentifierTypeFactory)
    contact = SubFactory(ContactFactory)

    class Meta:
        model = Individual


class EstateLateFactory(IndividualFactory):

    class Meta:
        model = EstateLate


class CompanyFactory(DjangoModelFactory):
    company_name = Faker("company")
    tax_number = Faker("pystr", max_chars=20)
    registration_number = Faker("pystr", max_chars=20)
    bank_account = SubFactory(BankAccountFactory)
    residential_address = SubFactory(ResidentialAddressFactory)
    postal_address = SubFactory(PostalAddressFactory)
    contact = SubFactory(ContactFactory)

    class Meta:
        model = Company


class IndividualClientFactory(DjangoModelFactory):

    uuid = uuid.uuid4()
    zanibal_id = Faker("pyint")
    zanibal_client_number = Faker("pystr", max_chars=10)
    juristic_person_individual = SubFactory(IndividualFactory)
    client_group = SubFactory(ClientGroupFactory)
    dwt_exemption_code = None
    dwt_percentage = 20

    class Meta:
        model = Client


class EstateLateClientFactory(IndividualClientFactory):
    juristic_person_individual = None
    juristic_person_estate_late = SubFactory(EstateLateFactory)

    class Meta:
        model = Client


class CompanyClientFactory(DjangoModelFactory):

    uuid = uuid.uuid4()
    zanibal_id = Faker("pyint")
    zanibal_client_number = Faker("pystr", max_chars=10)
    juristic_person_company = SubFactory(CompanyFactory)
    client_group = SubFactory(ClientGroupFactory)
    dwt_exemption_code = "64F(a)"
    dwt_percentage = 0

    class Meta:
        model = Client
