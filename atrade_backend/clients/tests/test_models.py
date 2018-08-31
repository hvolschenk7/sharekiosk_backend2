import copy

import pytest
from django.core.exceptions import ValidationError
from django.db import models

from .factories import JuristicPersonTypeFactory, IdentifierTypeFactory
from ..models import (
    Bank,
    BankAccount,
    Client,
    Contact,
    Individual,
    Organization,
    JuristicPersonModel,
    NextOfKin,
    DocumentType,
    Document,
    AddressModelMixin,
    IdentifierType, JuristicPersonType, ClientGroup)

pytestmark = pytest.mark.django_db


class TestBankModel:
    def test_string_representation(self):
        assert str(Bank(name="Test bank")) == "Test bank"


class TestBankAccountModel:
    def test_string_representation(self):
        bank = Bank(name="Test bank")
        bank_account = BankAccount(
            bank_name=bank,
            account_holder="John Doe",
            account_number=123,
            branch="Bank of evil",
            branch_code=123,
        )
        assert str(bank_account) == "123, John Doe (Test bank)"


class TestAddressModelMixin:
    def test_string_representation(self):
        class AddressTest(AddressModelMixin):
            line_1 = models.CharField("address line 1", max_length=150)

            line_2 = models.CharField(
                "address line 2", blank=True, null=True, max_length=150
            )

            province = models.CharField(
                "province", choices=AddressModelMixin.PROVINCE_CHOICES, max_length=50
            )

        address = AddressTest(
            line_1="123 Sesame Street",
            line_2="",
            city="Old town",
            province=AddressModelMixin.PROVINCE_CHOICES.Gauteng,
            post_code=123,
        )
        assert str(address) == "123 Sesame Street, Old town"

    def test_equality_operator(self):
        class AddressTestCmp(AddressModelMixin):
            line_1 = models.CharField("address line 1", max_length=150)

            line_2 = models.CharField(
                "address line 2", blank=True, null=True, max_length=150
            )

            province = models.CharField(
                "province", choices=AddressModelMixin.PROVINCE_CHOICES, max_length=50
            )

        address1 = AddressTestCmp(
            line_1="123 Sesame Street",
            line_2="",
            city="Old town",
            province=AddressModelMixin.PROVINCE_CHOICES.Gauteng,
            post_code=123,
        )

        address2 = copy.deepcopy(address1)
        assert address1 == address2

        address2 = copy.deepcopy(address1)
        address2.line_2 = "more info"
        assert address1 != address2

        address2 = copy.deepcopy(address1)
        address2.line_1 = "different info"
        assert address1 != address2

        address2 = copy.deepcopy(address1)
        address2.city = None
        assert address1 != address2


class TestClientGroup:
    def test_string_representation(self):
        group = ClientGroup(name="Regular")

        assert str(group) == "Regular"


class TestContactModel:
    def test_get_short_name(self):
        contact = Contact(first_name="John", last_name="Doe")

        assert contact.get_short_name() == "John"

    def test_get_short_name_none(self):
        contact = Contact()

        assert contact.get_short_name() == JuristicPersonModel.DEFAULT_NAME

    def test_get_full_name(self):
        contact = Contact(first_name="John", last_name="Doe")

        assert contact.get_full_name() == "John Doe"

    def test_get_full_name_partial(self):
        contact = Contact(first_name="John")

        assert contact.get_full_name() == "John"

    def test_get_full_name_none(self):
        contact = Contact()

        assert contact.get_full_name() == JuristicPersonModel.DEFAULT_NAME

    def test_string_representation(self):
        contact = Contact(first_name="John", last_name="Doe")

        assert str(contact) == contact.get_full_name()


class TestNextOfKinModel:
    def test_string_representation(self):
        nok = NextOfKin(name="Jane Doe", phone="+27123456789", relationship="Wife")
        assert str(nok) == "Jane Doe (Wife)"

    def test_clean(self):
        with pytest.raises(ValidationError):
            nok = NextOfKin(name="Jane Doe", relationship="Wife", phone="")
            nok.clean()


class TestIndividualModel:

    def test_string_representation(self):
        contact = Contact(first_name="John", last_name="Doe")
        individual = Individual(contact=contact)
        assert str(individual) == individual.contact.get_full_name()

    def test_clean_invalid_id(self):
        with pytest.raises(ValidationError):
            proto_id_type = IdentifierTypeFactory.build(luhn_formula_check=True)

            individual = Individual(
                identifier_type=proto_id_type,
                identifier="7733175014085",
                nationality="ZA",
            )

            individual.clean()

    def test_check_identifier(self):
        proto_id_type = IdentifierTypeFactory.build(luhn_formula_check=True)

        individual = Individual(
            identifier_type=proto_id_type,
            identifier="7703175014085",
            nationality="ZA",
        )

        individual._check_identifier()

    def test_check_identifier_too_short(self):
        with pytest.raises(ValidationError):
            proto_id_type = IdentifierTypeFactory.build(luhn_formula_check=True)

            individual = Individual(
                identifier_type=proto_id_type,
                identifier="123",
                nationality="ZA",
            )

            individual._check_identifier()

    def test_check_identifier_invalid_date(self):
        with pytest.raises(ValidationError):
            proto_id_type = IdentifierTypeFactory.build(luhn_formula_check=True)

            individual = Individual(
                identifier_type=proto_id_type,
                identifier="7713175014085",
                nationality="ZA",
            )

            individual._check_identifier()

    def test_check_identifier_invalid_number(self):
        with pytest.raises(ValidationError):
            proto_id_type = IdentifierTypeFactory.build(luhn_formula_check=True)

            individual = Individual(
                identifier_type=proto_id_type,
                identifier="7703175114085",
                nationality="ZA",
            )

            individual._check_identifier()


class TestJuristicPersonType:
    def test_string_representation(self):
        jp = JuristicPersonType(name="Estate late")

        assert str(jp) == "Estate late"


class TestOrganizationModel:
    def test_get_short_name(self):
        company = Organization(company_name="ACME (Pty) Ltd")

        assert company.get_short_name() == "ACME (Pty) Ltd"

    def test_get_short_name_none(self):
        company = Organization()

        assert company.get_short_name() == JuristicPersonModel.DEFAULT_NAME

    def test_get_full_name(self):
        company = Organization(company_name="ACME (Pty) Ltd")

        assert company.get_full_name() == "ACME (Pty) Ltd"

    def test_get_full_name_none(self):
        company = Organization()

        assert company.get_full_name() == JuristicPersonModel.DEFAULT_NAME

    def test_identifier(self):

        company = Organization(registration_number="12345")

        assert company.identifier == "12345"


class TestClientModel:
    def test_client_get_absolute_url(self, proto_client_individual):

        assert proto_client_individual.get_absolute_url() == f"/clients/{proto_client_individual.uuid}/"

    def test_type_individual(self, proto_client_individual):
        assert proto_client_individual.type == Client.INDIVIDUAL

    def test_type_organization(self, proto_client_organization):

        assert proto_client_organization.type == Client.ORGANIZATION

    def test_type_invalid(self, proto_client_individual):
        with pytest.raises(ValidationError):
            proto_client_individual.juristic_person_individual = None
            proto_client_individual.juristic_person_organization = None

            assert proto_client_individual.type == ""

    def test_get_short_name_individual(self, proto_client_individual):

        assert (
            proto_client_individual.get_short_name()
            == proto_client_individual.juristic_person_individual.contact.first_name
        )

    def test_get_short_name_organization(self, proto_client_organization):

        assert (
            proto_client_organization.get_short_name()
            == proto_client_organization.juristic_person_organization.company_name
        )

    def test_get_full_name_individual(self, proto_client_individual):

        assert (
            proto_client_individual.get_full_name()
            == proto_client_individual.juristic_person_individual.get_full_name()
        )

    def test_get_full_name_organization(self, proto_client_organization):
        assert (
            proto_client_organization.get_full_name()
            == proto_client_organization.juristic_person_organization.company_name
        )

    def test_string_representation(self, proto_client_individual):
        proto_client_individual.save()
        assert (
            str(proto_client_individual)
            == f"{proto_client_individual.id} - {proto_client_individual.juristic_person_individual.get_full_name()}"
        )

    def test_string_representation_fallback(self, proto_client_individual):
        proto_client_individual.juristic_person_individual = None

        assert str(proto_client_individual) == f"Unknown - {JuristicPersonModel.DEFAULT_NAME}"

    def test_juristic_person(self, proto_client_individual):
        assert (
            proto_client_individual.juristic_person.get_full_name()
            == proto_client_individual.juristic_person_individual.get_full_name()
        )

    def test_juristic_person_none(self, proto_client_individual):
        proto_client_individual.juristic_person_individual = None

        assert proto_client_individual.juristic_person is None

    def test_juristic_person_setter(self, proto_client_individual, proto_client_organization):
        assert (
            proto_client_organization.juristic_person.get_full_name()
            == proto_client_organization.juristic_person_organization.get_full_name()
        )

        assert (
            proto_client_individual.juristic_person.get_full_name()
            == proto_client_individual.juristic_person_individual.get_full_name()
        )

    def test_juristic_person_setter_invalid(self, proto_client_individual):
        with pytest.raises(ValidationError):
            proto_client_individual.juristic_person = ""

    def test_juristic_person_setter_none(self, proto_client_individual):

        assert proto_client_individual.juristic_person is not None
        proto_client_individual.juristic_person = None
        assert proto_client_individual.juristic_person is None

    def test_is_individual(self, proto_client_individual):
        assert proto_client_individual.is_individual
        assert not proto_client_individual.is_organization

    def test_is_organization(self, proto_client_organization):
        assert not proto_client_organization.is_individual
        assert proto_client_organization.is_organization

    def test_get_type_display(self, proto_client_individual):
        assert proto_client_individual.get_type_display() == "Individual"

    def test_get_absolute_url(self, proto_client_individual):
        assert proto_client_individual.get_absolute_url() == f"/clients/{proto_client_individual.uuid}/"

    def test_save_checks_juristic_person_is_set(self, proto_client_individual):
        with pytest.raises(ValidationError):
            proto_client_individual.juristic_person = None

            proto_client_individual.save()

    def test_save_checks_dividend_withholding_tax_individual(
        self, proto_client_individual
    ):
        proto_client_individual.dwt_exemption_code = ""
        proto_client_individual.dwt_percentage = 20

        proto_client_individual.save()

    def test_save_checks_dividend_withholding_tax_individual_invalid_code(
        self, proto_client_individual
    ):
        with pytest.raises(ValidationError):
            proto_client_individual.dwt_exemption_code = "64F(a)"
            proto_client_individual.dwt_percentage = 20

            proto_client_individual.save()

    def test_save_checks_dividend_withholding_tax_individual_percentage_not_20(
        self, proto_client_individual
    ):
        with pytest.raises(ValidationError):
            proto_client_individual.dwt_exemption_code = ""
            proto_client_individual.dwt_percentage = 0

            proto_client_individual.save()

    def test_save_checks_dividend_withholding_tax_organization(
        self, proto_client_organization
    ):
        proto_client_organization.dwt_exemption_code = "64F(a)"
        proto_client_organization.dwt_percentage = 0

        proto_client_organization.save()

    def test_save_checks_dividend_withholding_tax_organization_no_code(
        self, proto_client_organization
    ):
        proto_client_organization.dwt_percentage = 0

        proto_client_organization.save()

    def test_save_checks_dividend_withholding_tax_organization_empty_code(
        self, proto_client_organization
    ):
        proto_client_organization.dwt_exemption_code = ""
        proto_client_organization.dwt_percentage = 0

        proto_client_organization.save()

    def test_save_checks_dividend_withholding_tax_organization_wrong_code(
        self, proto_client_organization
    ):
        with pytest.raises(ValidationError):
            proto_client_organization.dwt_exemption_code = "123"
            proto_client_organization.dwt_percentage = 0

            proto_client_organization.save()

    def test_save_checks_dividend_withholding_tax_organization_percentage_not_0(
        self, proto_client_organization
    ):
        with pytest.raises(ValidationError):
            proto_client_organization.dwt_exemption_code = "64F(a)"
            proto_client_organization.dwt_percentage = 20

            proto_client_organization.save()


class TestDocumentTypeModel:
    def test_string_representation_no_client_type(self):
        doc_type = DocumentType(type="Bank statement")
        assert str(doc_type) == "Bank statement"

    def test_string_representation(self):
        doc_type = DocumentType(type="Bank statement", for_client_type=JuristicPersonTypeFactory.build())
        assert str(doc_type) == "Bank statement - Test type"


class TestDocumentModel:
    def test_string_representation(self):
        doc = Document(file="bank_statement.pdf")
        assert str(doc) == "bank_statement.pdf"


class TestIdentifierType:
    def test_string_representation(self):
        id_type = IdentifierType(type="International passport", luhn_formula_check=False)
        assert str(id_type) == "International passport"

        id_type = IdentifierType(type="Identity document", luhn_formula_check=True)
        assert str(id_type) == "Identity document (checked)"
