import os
import random
from datetime import datetime, timedelta

from django.contrib.contenttypes.models import ContentType

import factory.fuzzy
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.validators import EMPTY_VALUES
from django.db.models.fields.files import FieldFile
from django.utils import timezone
from djangoyearlessdate.helpers import YearlessDate

from faker import Faker
from faker_e164.providers import E164Provider

from sharekiosk_backend.core.tests.factories import FixtureFactory
from sharekiosk_backend.market.tests.factories import SecurityFactory
from sharekiosk_backend.users.tests.factories import UserFactory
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
    AddressModel,
    JuristicPersonMixin,
    CashInstruction,
    MarketOrder,
)

factory.Faker.add_provider(E164Provider)
fake = Faker()

root = os.path.dirname(__file__).rsplit("/", 1)[0]


class BankFixtureFactory(FixtureFactory):
    file_path = f"{root}/fixtures/bank.json"

    model = Bank
    unique_fields = ("name",)


class BankFactory(factory.DjangoModelFactory):
    @classmethod
    def _create(cls, model_class, *args, **kwargs):
        if not kwargs:
            return BankFixtureFactory.create()
        else:
            return super()._create(model_class=model_class, *args, **kwargs)

    class Meta:
        model = Bank


class BankAccountFactory(factory.DjangoModelFactory):
    account_holder = "Dummy account holder"
    account_number = factory.Faker("iban")

    @classmethod
    def _create(cls, model_class, *args, **kwargs):
        manager = cls._get_manager(model_class)
        kwargs["bank_name"] = BankFixtureFactory.create()

        return manager.create(*args, **kwargs)

    @factory.post_generation
    def bank_name(self, create, extracted, **kwargs):
        if extracted is not None:
            self.bank_name = extracted

        elif create is False and getattr(self, "bank_name", None) is None:
            self.bank_name = BankFixtureFactory.create()

    class Meta:
        model = BankAccount


class CashInstructionFactory(factory.DjangoModelFactory):
    account = factory.SubFactory(
        "sharekiosk_backend.registry.tests.factories.AccountFactory"
    )

    type = factory.fuzzy.FuzzyChoice(
        [choice[0] for choice in CashInstruction.TYPE_CHOICES]
    )
    amount = factory.Faker("pydecimal", left_digits=5, right_digits=2, positive=False)
    reference = factory.Faker("pystr", max_chars=36)

    status = factory.fuzzy.FuzzyChoice(
        [choice[0] for choice in CashInstruction.STATUS_CHOICES]
    )
    status_message = factory.Faker("sentence", nb_words=5)

    class Meta:
        model = CashInstruction


class DocumentTypeFactory(factory.DjangoModelFactory):
    # NOTE: only able to 'create' DocumentTypes. Doing a 'build' raises a SIGABRT - can't figure out why
    type = factory.Faker("pystr", max_chars=20)
    required = factory.Faker("boolean")

    @factory.post_generation
    def juristic_person_type(self, create, extracted, **kwargs):
        if extracted not in EMPTY_VALUES:
            self.juristic_person_type.add(extracted)

        elif extracted != "":
            # Create a document type for a random juristic person type.
            person_type = random.choice(
                [
                    model_name.split("_")[-1]
                    for model_name in JuristicPersonMixin.get_configured_person_types()
                ]
            )

            self.juristic_person_type.add(ContentType.objects.get(model=person_type))

    class Meta:
        model = DocumentType


class AlternateContactFactory(factory.DjangoModelFactory):
    name = factory.LazyAttribute(
        lambda p: "{} {}".format(fake.first_name(), fake.last_name())
    )
    phone = factory.Faker("e164")

    class Meta:
        model = AlternateContact


class ResidentialAddressFactory(factory.DjangoModelFactory):
    line_1 = factory.Faker("street_address")
    province = factory.fuzzy.FuzzyChoice(
        [choice[0] for choice in AddressModel.PROVINCE_CHOICES]
    )
    city = factory.Faker("city")
    country = factory.Faker("country_code")

    class Meta:
        model = ResidentialAddress


class MarketOrderFactory(factory.DjangoModelFactory):
    account = factory.SubFactory(
        "sharekiosk_backend.registry.tests.factories.AccountFactory"
    )

    security = factory.SubFactory(SecurityFactory)

    quantity = factory.Faker("pyint")
    status = factory.fuzzy.FuzzyChoice(
        [choice[0] for choice in MarketOrder.STATUS_CHOICES]
    )

    type = factory.fuzzy.FuzzyChoice([choice[0] for choice in MarketOrder.TYPE_CHOICES])

    price = factory.Faker("pyint")

    side = (
        MarketOrder.SIDE_CHOICES.buy
    )  # Can't do sell without also providing client with holdings.

    time_in_force = (
        MarketOrder.TIME_IN_FORCE_CHOICES.day
    )  # Need to populate additional FIX fields for other time_in_force.

    @factory.post_generation
    def expire_date(self, create, extracted, **kwargs):
        if extracted is not None:
            self.expire_date = extracted

        elif getattr(self, "expire_date", None) is None:
            self.expire_date = (timezone.now() + timedelta(days=1)).date()

    class Meta:
        model = MarketOrder


class PostalAddressFactory(factory.DjangoModelFactory):
    line_1 = factory.Faker("street_address")
    province = factory.fuzzy.FuzzyChoice(
        [choice[0] for choice in AddressModel.PROVINCE_CHOICES]
    )
    city = factory.Faker("city")
    country = factory.Faker("country_code")

    class Meta:
        model = PostalAddress


class ContactFactory(factory.DjangoModelFactory):
    first_name = factory.Faker("first_name")
    last_name = factory.Faker("last_name")
    cell_phone = factory.Faker("e164")
    email_address = factory.Faker("free_email")
    alternate_contact = factory.SubFactory(AlternateContactFactory)

    class Meta:
        model = Contact


class ClientGroupFixtureFactory(FixtureFactory):
    file_path = f"{root}/fixtures/client_group.json"

    model = ClientGroup
    unique_fields = ("name",)


class ClientGroupFactory(factory.DjangoModelFactory):
    @classmethod
    def _create(cls, model_class, *args, **kwargs):
        if not kwargs:
            return ClientGroupFixtureFactory.create()
        else:
            return super()._create(model_class=model_class, *args, **kwargs)

    class Meta:
        model = ClientGroup


class IdentifierTypeFixtureFactory(FixtureFactory):
    file_path = f"{root}/fixtures/identifier_type.json"

    model = IdentifierType
    unique_fields = ("type",)


class IdentifierTypeFactory(factory.DjangoModelFactory):
    @classmethod
    def _create(cls, model_class, *args, **kwargs):
        if not kwargs:
            return IdentifierTypeFixtureFactory.create()
        else:
            return super()._create(model_class=model_class, *args, **kwargs)

    class Meta:
        model = IdentifierType


class IndividualFactory(factory.DjangoModelFactory):
    date_of_birth = datetime.strptime("1977-03-17 UTC", "%Y-%m-%d %Z").date()
    # Note: these ID numbers won't be valid or pass luhn formula checks.
    #       Pass in a valid ID number explicitly if the test depends on
    #       a valid ID number - e.g. IndividualFactory.build(identifier="7703175014085")
    identifier = factory.Faker("pystr", max_chars=10)
    tax_number = factory.Faker("pystr", max_chars=20)
    bank_account = factory.SubFactory(BankAccountFactory)
    residential_address = factory.SubFactory(ResidentialAddressFactory)
    postal_address = factory.SubFactory(PostalAddressFactory)
    contact = factory.SubFactory(ContactFactory)

    fica_compliant = False

    @classmethod
    def _create(cls, model_class, *args, **kwargs):
        manager = cls._get_manager(model_class)
        kwargs["identifier_type"] = IdentifierTypeFixtureFactory.create(index=2)

        return manager.create(*args, **kwargs)

    @factory.post_generation
    def identifier_type(self, create, extracted, **kwargs):
        if extracted is not None:
            self.identifier_type = extracted

        elif create is False and getattr(self, "identifier_type", None) is None:
            self.identifier_type = IdentifierTypeFixtureFactory.create(index=2)

    class Meta:
        model = Individual


class DocumentFactory(factory.DjangoModelFactory):

    type = factory.SubFactory(DocumentTypeFactory)
    status = "N"

    @factory.post_generation
    def file(self, create, extracted, **kwargs):
        if extracted is not None:
            self.file = extracted

        else:
            file = (
                SimpleUploadedFile(
                    fake.file_name(), fake.binary(length=1024), fake.mime_type()
                ),
            )
            self.file = FieldFile(self, self.file, file[0].name)

    class Meta:
        model = Document


class CompanyFactory(factory.DjangoModelFactory):
    name = factory.Faker("company")
    tax_number = factory.Faker("pystr", max_chars=20)
    registration_number = factory.Faker("pystr", max_chars=20)
    bank_account = factory.SubFactory(BankAccountFactory)
    residential_address = factory.SubFactory(ResidentialAddressFactory)
    postal_address = factory.SubFactory(PostalAddressFactory)
    contact = factory.SubFactory(ContactFactory)
    tax_year_end = YearlessDate(28, 2)

    fica_compliant = False

    class Meta:
        model = Company


class TrustFactory(factory.DjangoModelFactory):
    name = factory.Faker("company")
    tax_number = factory.Faker("pystr", max_chars=20)
    trust_number = factory.Faker("pystr", max_chars=20)
    bank_account = factory.SubFactory(BankAccountFactory)
    residential_address = factory.SubFactory(ResidentialAddressFactory)
    postal_address = factory.SubFactory(PostalAddressFactory)
    contact = factory.SubFactory(ContactFactory)
    tax_year_end = YearlessDate(28, 2)

    fica_compliant = False

    class Meta:
        model = Trust


class IndividualClientFactory(factory.DjangoModelFactory):
    user = factory.SubFactory(UserFactory)
    client_id = factory.Faker("pyint", max_value=999999)
    juristic_person_individual = factory.SubFactory(IndividualFactory)
    dwt_exemption_code = None
    dwt_percentage = Client.DEFAULT_DWT_PERCENTAGE

    @classmethod
    def _create(cls, model_class, *args, **kwargs):
        manager = cls._get_manager(model_class)
        kwargs["client_group"] = ClientGroupFixtureFactory.create()

        return manager.create(*args, **kwargs)

    @factory.post_generation
    def client_group(self, create, extracted, **kwargs):
        if extracted is not None:
            self.client_group = extracted

        elif create is False and getattr(self, "client_group", None) is None:
            self.client_group = ClientGroupFixtureFactory.create()

    @factory.post_generation
    def email_address(self, create, extracted, **kwargs):
        # Ensure that User always has the same email address as the underlying JuristicPerson
        if extracted is None:
            self.user.email = self.juristic_person_individual.contact.email_address

    class Meta:
        model = Client


class CompanyClientFactory(factory.DjangoModelFactory):
    user = factory.SubFactory(UserFactory)
    client_id = factory.Faker("pyint", max_value=999999)
    juristic_person_company = factory.SubFactory(CompanyFactory)
    dwt_exemption_code = "64F(a)"
    dwt_percentage = 0

    @classmethod
    def _create(cls, model_class, *args, **kwargs):
        manager = cls._get_manager(model_class)
        kwargs["client_group"] = ClientGroupFixtureFactory.create()

        return manager.create(*args, **kwargs)

    @factory.post_generation
    def client_group(self, create, extracted, **kwargs):
        if extracted is not None:
            self.client_group = extracted

        elif create is False and getattr(self, "client_group", None) is None:
            self.client_group = ClientGroupFixtureFactory.create()

    @factory.post_generation
    def email_address(self, create, extracted, **kwargs):
        # Ensure that User always has the same email address as the underlying JuristicPerson
        if extracted is None:
            self.user.email = self.juristic_person_company.contact.email_address

    class Meta:
        model = Client


class TrustClientFactory(factory.DjangoModelFactory):
    user = factory.SubFactory(UserFactory)
    client_id = factory.Faker("pyint", max_value=999999)
    juristic_person_trust = factory.SubFactory(TrustFactory)
    dwt_exemption_code = "64F(a)"
    dwt_percentage = 0

    @classmethod
    def _create(cls, model_class, *args, **kwargs):
        manager = cls._get_manager(model_class)
        kwargs["client_group"] = ClientGroupFixtureFactory.create()

        return manager.create(*args, **kwargs)

    @factory.post_generation
    def client_group(self, create, extracted, **kwargs):
        if extracted is not None:
            self.client_group = extracted

        elif create is False and getattr(self, "client_group", None) is None:
            self.client_group = ClientGroupFixtureFactory.create()

    @factory.post_generation
    def email_address(self, create, extracted, **kwargs):
        # Ensure that User always has the same email address as the underlying JuristicPerson
        if extracted is None:
            self.user.email = self.juristic_person_trust.contact.email_address

    class Meta:
        model = Client
