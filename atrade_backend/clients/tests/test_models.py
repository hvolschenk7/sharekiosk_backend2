import copy
from datetime import datetime, timedelta
from decimal import Decimal

import pytest
from django.contrib.auth.models import Group
from django.contrib.contenttypes.models import ContentType
from django.core import mail
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from wtfix.protocol.common import MsgType

from atrade_backend.auth.utils import REGISTRATION_ADMIN_GROUP
from atrade_backend.core import utils
from atrade_backend.market.tests.factories import SecurityFactory
from atrade_backend.registry.models import Holdings
from atrade_backend.registry.tests.factories import HoldingsFactory
from atrade_backend.users.tests.factories import UserFactory
from ...core.fields import AuditedModelFieldTracker
from .factories import (
    IdentifierTypeFactory,
    IndividualClientFactory,
    DocumentTypeFactory,
    ClientGroupFactory,
    IndividualFactory,
    CompanyFactory,
    CompanyClientFactory,
    TrustFactory,
    CashInstructionFactory,
    MarketOrderFactory,
)
from ..models import (
    Bank,
    BankAccount,
    Contact,
    Individual,
    Company,
    JuristicPersonModel,
    AlternateContact,
    Document,
    AddressModel,
    IdentifierType,
    ClientGroup,
    JuristicPersonMixin,
    get_default_id_type,
    get_default_client_group,
    DocumentType,
    Client,
    Trust,
    CashInstruction,
    MarketOrder,
)


def test_get_default_id_type():
    IdentifierTypeFactory.create(type="Test ID type", default=True)
    assert IdentifierType.objects.get(id=get_default_id_type()).type == "Test ID type"


def test_get_default_client_group():
    ClientGroupFactory.create(name="Test group", default=True)
    assert ClientGroup.objects.get(id=get_default_client_group()).name == "Test group"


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


class TestAddressModel:
    def test_string_representation(self):
        class AddressTest(AddressModel):
            line_1 = models.CharField("address line 1", max_length=150)

            line_2 = models.CharField(
                "address line 2", blank=True, null=True, max_length=150
            )

            province = models.CharField(
                "province", choices=AddressModel.PROVINCE_CHOICES, max_length=50
            )

            change_tracker = AuditedModelFieldTracker()

        address = AddressTest(
            line_1="123 Sesame Street",
            line_2="",
            city="Old town",
            province=AddressModel.PROVINCE_CHOICES.Gauteng,
            post_code=123,
        )
        assert str(address) == "123 Sesame Street, Old town"

    def test_equality_operator(self):
        class AddressTestCmp(AddressModel):
            line_1 = models.CharField("address line 1", max_length=150)

            line_2 = models.CharField(
                "address line 2", blank=True, null=True, max_length=150
            )

            province = models.CharField(
                "province", choices=AddressModel.PROVINCE_CHOICES, max_length=50
            )

            change_tracker = AuditedModelFieldTracker()

        address1 = AddressTestCmp(
            line_1="123 Sesame Street",
            line_2="",
            city="Old town",
            province=AddressModel.PROVINCE_CHOICES.Gauteng,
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


class TestCashInstruction:
    @pytest.mark.parametrize(
        "status_choice", [choice[0] for choice in CashInstruction.STATUS_CHOICES]
    )
    def test_validate_state_transition_valid_status_does_not_raise_validation_error(
        self, status_choice
    ):
        instruction = CashInstructionFactory.create(
            instruction_type=CashInstruction.TYPE_CHOICES.deposit,
            status=CashInstruction.STATUS_CHOICES.new,
        )

        instruction.status = status_choice
        instruction._validate_state_transition()

    def test_validate_state_transition_on_first_save_is_no_op(self):
        instruction = CashInstructionFactory.build(
            instruction_type=CashInstruction.TYPE_CHOICES.deposit,
            status=CashInstruction.STATUS_CHOICES.new,
        )
        instruction._validate_state_transition()

    @pytest.mark.parametrize(
        "status_choice",
        [
            CashInstruction.STATUS_CHOICES.pending,
            CashInstruction.STATUS_CHOICES.cancelled,
        ],
    )
    def test_validate_state_transition_raises_validation_errors_for_invalid_state_transitions(
        self, status_choice
    ):
        with pytest.raises(ValidationError):

            instruction = CashInstructionFactory.create(
                instruction_type=CashInstruction.TYPE_CHOICES.deposit,
                status=CashInstruction.STATUS_CHOICES.pending,
            )

            instruction.status = status_choice
            instruction._validate_state_transition()

    def test_validate_amount_sign_changes_sign_to_match_instruction_type(self):
        instruction = CashInstructionFactory.build(
            instruction_type=CashInstruction.TYPE_CHOICES.deposit,
            amount=Decimal(-100.00),
        )
        instruction._validate_amount_sign()
        assert instruction.amount == Decimal(100.00)

        instruction.instruction_type = CashInstruction.TYPE_CHOICES.withdraw
        instruction._validate_amount_sign()
        assert instruction.amount == Decimal(-100.00)

    def test_validate_available_cash_raises_validation_error_if_insufficient_funds_for_withdrawal(
        self, proto_client_individual_with_holdings
    ):
        with pytest.raises(ValidationError):

            instruction = CashInstructionFactory.build(
                client=proto_client_individual_with_holdings,
                instruction_type=CashInstruction.TYPE_CHOICES.withdraw,
                amount=Decimal(-100.00),
            )
            instruction._validate_available_cash()

    def test_new_instruction_sends_instruction_receipt_email(self):
        instruction = CashInstructionFactory.build(
            client=IndividualClientFactory.create(),
            instruction_type=CashInstruction.TYPE_CHOICES.deposit,
            status=CashInstruction.STATUS_CHOICES.new,
        )

        instruction.save()
        assert len(mail.outbox) == 1
        assert "New cash instruction received" in mail.outbox[0].subject

    def test_edit_new_does_not_send_instruction_receipt_email(self):
        instruction = CashInstructionFactory.create(
            instruction_type=CashInstruction.TYPE_CHOICES.deposit,
            status=CashInstruction.STATUS_CHOICES.new,
        )

        mail.outbox.clear()

        instruction.amount = Decimal(10.00)
        instruction.save()
        assert len(mail.outbox) == 0

    def test_new_reconciled_deposit_sends_deposit_completed_email(self):
        instruction = CashInstructionFactory.create(
            instruction_type=CashInstruction.TYPE_CHOICES.deposit,
            status=CashInstruction.STATUS_CHOICES.new,
        )

        mail.outbox.clear()

        instruction.status = CashInstruction.STATUS_CHOICES.reconciled
        instruction.save()
        assert len(mail.outbox) == 1
        assert "New funds have been allocated to your account" in mail.outbox[0].subject

    def test_new_reconciled_does_not_sends_deposit_completed_email_for_withdrawals(
        self, proto_client_individual_with_holdings
    ):
        instruction = CashInstructionFactory.create(
            client=proto_client_individual_with_holdings,
            instruction_type=CashInstruction.TYPE_CHOICES.withdraw,
            status=CashInstruction.STATUS_CHOICES.new,
            amount=Decimal(10.00),
        )

        mail.outbox.clear()

        instruction.status = CashInstruction.STATUS_CHOICES.reconciled
        instruction.save()
        assert len(mail.outbox) == 0


class TestClientGroup:
    def test_string_representation(self):
        group = ClientGroupFactory.build(name="Some group")

        assert str(group) == "Some group"

    def test_string_representation_default(self):
        group = ClientGroupFactory.build(name="Some group", default=True)

        assert str(group) == "Some group (default)"

    def test_save_sets_single_default(self):
        ClientGroupFactory.create(name="Orig group", default=True)
        new_group = ClientGroupFactory.build(name="New group", default=True)

        assert ClientGroup.objects.get(default=True).name == "Orig group"
        new_group.save()
        assert ClientGroup.objects.get(default=True).name == "New group"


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


class TestAlternateContactModel:
    def test_string_representation(self):
        nok = AlternateContact(
            name="Jane Doe", phone="+27123456789", relationship="Wife"
        )
        assert str(nok) == "Jane Doe (Wife)"

    def test_clean(self):
        with pytest.raises(ValidationError):
            nok = AlternateContact(name="Jane Doe", relationship="Wife", phone="")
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
            identifier_type=proto_id_type, identifier="7703175014085", nationality="ZA"
        )

        individual._check_identifier()

    def test_check_identifier_too_short(self):
        with pytest.raises(ValidationError):
            proto_id_type = IdentifierTypeFactory.build(luhn_formula_check=True)

            individual = Individual(
                identifier_type=proto_id_type, identifier="123", nationality="ZA"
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

    def test_prefix_deceased(self):
        proto_individual = IndividualFactory.build()
        assert proto_individual.is_deceased is False
        assert proto_individual.name_prefix == ""

        proto_individual.date_of_death = datetime.strftime(timezone.now(), "%Y-%m-%d")

        assert proto_individual.is_deceased is True
        assert proto_individual.name_prefix.lower().startswith("estate late")

    def test_prefix_insolvent(self):
        proto_individual = IndividualFactory.build()
        assert proto_individual.is_insolvent is False
        assert proto_individual.name_prefix == ""

        proto_individual.date_of_insolvency = datetime.strftime(
            timezone.now(), "%Y-%m-%d"
        )

        assert proto_individual.is_insolvent is True
        assert proto_individual.name_prefix.lower().startswith("insolvent estate")

    def test_prefix_all(self):
        proto_individual = IndividualFactory.build()

        proto_individual.date_of_death = datetime.strftime(timezone.now(), "%Y-%m-%d")
        proto_individual.date_of_insolvency = datetime.strftime(
            timezone.now(), "%Y-%m-%d"
        )

        assert (
            "estate late" in proto_individual.name_prefix.lower()
            and "insolvent estate" in proto_individual.name_prefix.lower()
        )


class TestJuristicPersonModel:
    def test_get_documents_by_status(self, individual_client_with_docs):
        assert (
            len(individual_client_with_docs.juristic_person.get_documents_by_status([]))
            == 2
        )
        assert (
            len(
                individual_client_with_docs.juristic_person.get_documents_by_status(
                    [Document.STATUS_CHOICES.N]
                )
            )
            == 1
        )

    def test_get_outstanding_document_types_required(self, individual_client_with_docs):
        assert (
            len(
                individual_client_with_docs.juristic_person.get_outstanding_document_types()
            )
            == 1
        )

    def test_get_outstanding_document_types_ignores_rejected_docs(
        self, individual_client_with_docs
    ):
        doc = individual_client_with_docs.juristic_person.documents.first()
        doc.status = Document.STATUS_CHOICES.R
        doc.save()

        assert (
            len(
                individual_client_with_docs.juristic_person.get_outstanding_document_types()
            )
            == 2
        )

    def test_get_outstanding_document_types_optional(self, individual_client_with_docs):
        bank_doc = DocumentType.objects.get(type="Bank account")
        bank_doc.required = False
        bank_doc.save()

        assert (
            len(
                individual_client_with_docs.juristic_person.get_outstanding_document_types()
            )
            == 0
        )

    def test_get_outstanding_document_types_filter_no_match(
        self, individual_client_with_docs
    ):
        DocumentTypeFactory.create(
            type="Executor letter",
            required=True,
            juristic_person_type="",
            filter_string="date_of_death",
        )

        assert (
            len(
                individual_client_with_docs.juristic_person.get_outstanding_document_types()
            )
            == 1
        )

    def test_get_outstanding_document_types_filter_not_none(
        self, individual_client_with_docs
    ):
        DocumentTypeFactory.create(
            type="Executor letter",
            required=True,
            juristic_person_type="",
            filter_string="date_of_death",
        )
        individual_client_with_docs.juristic_person_individual.date_of_death = (
            timezone.now()
        )
        individual_client_with_docs.juristic_person_individual.save()

        assert (
            len(
                individual_client_with_docs.juristic_person.get_outstanding_document_types()
            )
            == 2
        )

    def test_get_outstanding_document_types_filter_equals_value(
        self, individual_client_with_docs
    ):
        DocumentTypeFactory.create(
            type="Foreign co. docs",
            required=True,
            juristic_person_type="",
            filter_string="resident_status=N",
        )
        individual_client_with_docs.juristic_person_individual.save()

        assert (
            len(
                individual_client_with_docs.juristic_person.get_outstanding_document_types()
            )
            == 1
        )

        individual_client_with_docs.juristic_person_individual.resident_status = "N"
        individual_client_with_docs.juristic_person_individual.save()

        assert (
            len(
                individual_client_with_docs.juristic_person.get_outstanding_document_types()
            )
            == 2
        )


class TestJuristicPersonMixin:
    def test_type_individual(self, proto_client_individual):
        assert proto_client_individual.type == Individual._meta.verbose_name.title()

    def test_type_company(self, proto_client_company):
        assert proto_client_company.type == Company._meta.verbose_name.title()

    def test_type_trust(self, proto_client_trust):
        assert proto_client_trust.type == Trust._meta.verbose_name.title()

    def test_type_invalid(self, proto_client_individual):
        with pytest.raises(ValidationError):
            proto_client_individual.juristic_person_individual = None
            proto_client_individual.juristic_person_company = None

            proto_client_individual.type

    def test_get_configured_person_types(self):
        configured_types = JuristicPersonMixin.get_configured_person_types()

        assert all(
            [
                person_type in JuristicPersonMixin.get_configured_person_types()
                for person_type in configured_types
            ]
        )
        assert len(JuristicPersonMixin.get_configured_person_types()) == len(
            configured_types
        )

    def test_juristic_person(
        self, proto_client_company, proto_client_individual, proto_client_trust
    ):
        assert (
            proto_client_company.juristic_person.get_full_name()
            == proto_client_company.juristic_person_company.get_full_name()
        )

        assert (
            proto_client_individual.juristic_person.get_full_name()
            == proto_client_individual.juristic_person_individual.get_full_name()
        )

        assert (
            proto_client_trust.juristic_person.get_full_name()
            == proto_client_trust.juristic_person_trust.get_full_name()
        )

    def test_juristic_person_none_raises_exception(self, proto_client_individual):
        with pytest.raises(ValidationError):
            proto_client_individual.juristic_person_individual = None

            proto_client_individual.juristic_person

    def test_juristic_person_setter_individual(self, proto_client_individual):
        proto_client_individual.juristic_person = None
        proto_new_person = IndividualFactory.create()

        proto_client_individual.juristic_person = proto_new_person
        assert (
            proto_client_individual.juristic_person.get_full_name()
            == proto_new_person.get_full_name()
        )

        assert proto_client_individual.type == "Individual"

    def test_juristic_person_setter_company(self, proto_client_company):
        proto_client_company.juristic_person = None
        proto_new_company = CompanyFactory.create()

        proto_client_company.juristic_person = proto_new_company
        assert (
            proto_client_company.juristic_person.get_full_name()
            == proto_new_company.get_full_name()
        )

        assert proto_client_company.type == "Company"

    def test_juristic_person_setter_trust(self, proto_client_trust):
        proto_client_trust.juristic_person = None
        proto_new_trust = TrustFactory.create()

        proto_client_trust.juristic_person = proto_new_trust
        assert (
            proto_client_trust.juristic_person.get_full_name()
            == proto_new_trust.get_full_name()
        )

        assert proto_client_trust.type == "Trust"

    def test_juristic_person_setter_invalid(self, proto_client_individual):
        with pytest.raises(ValidationError):
            proto_client_individual.juristic_person = ""

    def test_juristic_person_setter_none(self, proto_client_individual):
        with pytest.raises(ValidationError):
            assert proto_client_individual.juristic_person is not None
            proto_client_individual.juristic_person = None
            proto_client_individual.juristic_person

    def test_is_individual(self, proto_client_individual):
        assert proto_client_individual.is_individual
        assert not proto_client_individual.is_company

    def test_is_company(self, proto_client_company):
        assert not proto_client_company.is_individual
        assert proto_client_company.is_company


class TestCompanyModel:
    def test_get_short_name(self):
        company = Company(name="ACME (Pty) Ltd")

        assert company.get_short_name() == "ACME (Pty) Ltd"

    def test_get_short_name_none(self):
        company = Company()

        assert company.get_short_name() == JuristicPersonModel.DEFAULT_NAME

    def test_get_full_name(self):
        company = Company(name="ACME (Pty) Ltd")

        assert company.get_full_name() == "ACME (Pty) Ltd"

    def test_get_full_name_none(self):
        company = Company()

        assert company.get_full_name() == JuristicPersonModel.DEFAULT_NAME

    def test_identifier(self):

        company = Company(registration_number="12345")

        assert company.identifier == "12345"


class TestClientModel:
    def test_client_get_absolute_url(self, proto_client_individual):
        assert (
            proto_client_individual.get_absolute_url()
            == f"/clients/{proto_client_individual.uuid}/"
        )

    def test_get_short_name_individual(self, proto_client_individual):
        assert (
            proto_client_individual.get_short_name()
            == proto_client_individual.juristic_person_individual.contact.first_name
        )

    def test_get_short_name_company(self, proto_client_company):

        assert (
            proto_client_company.get_short_name()
            == proto_client_company.juristic_person_company.name
        )

    def test_get_short_name_trust(self, proto_client_trust):

        assert (
            proto_client_trust.get_short_name()
            == proto_client_trust.juristic_person_trust.name
        )

    def test_get_full_name_individual(self, proto_client_individual):
        assert (
            proto_client_individual.get_full_name()
            == proto_client_individual.juristic_person_individual.get_full_name()
        )

    def test_get_full_name_company(self,):
        proto_client_company = CompanyClientFactory.build()
        assert (
            proto_client_company.get_full_name()
            == proto_client_company.juristic_person_company.name
        )

    def test_get_full_name_trust(self,):
        proto_client_trust = CompanyClientFactory.build()
        assert (
            proto_client_trust.get_full_name()
            == proto_client_trust.juristic_person_company.name
        )

    def test_string_representation(self):
        proto_client_individual = IndividualClientFactory.create()
        assert (
            str(proto_client_individual)
            == f"{proto_client_individual.account_id} - {proto_client_individual.juristic_person_individual.get_full_name()}"
        )

    def test_string_representation_fallback(self):
        proto_client_individual = IndividualClientFactory.create(account_id=None)
        proto_client_individual.juristic_person_individual.contact.first_name = None
        proto_client_individual.juristic_person_individual.contact.last_name = None

        assert (
            str(proto_client_individual)
            == f"(Unlinked) - {JuristicPersonModel.DEFAULT_NAME}"
        )

    def test_string_representation_fallback_not_saved(self):
        proto_client_individual = IndividualClientFactory.build(account_id=None)
        proto_client_individual.juristic_person_individual.contact.first_name = None
        proto_client_individual.juristic_person_individual.contact.last_name = None

        assert (
            str(proto_client_individual)
            == f"(Unlinked) - {JuristicPersonModel.DEFAULT_NAME}"
        )

    def test_get_absolute_url(self, proto_client_individual):
        assert (
            proto_client_individual.get_absolute_url()
            == f"/clients/{proto_client_individual.uuid}/"
        )

    def test_save_checks_juristic_person_is_set(self, proto_client_individual):
        with pytest.raises(ValidationError):
            proto_client_individual.juristic_person = None

            proto_client_individual.save()

    def test_save_checks_dividend_withholding_tax_individual(self):
        proto_client_individual = IndividualClientFactory.create()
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

    def test_save_checks_dividend_withholding_tax_company(self):
        proto_client_company = CompanyClientFactory.create()
        proto_client_company.dwt_exemption_code = "64F(a)"
        proto_client_company.dwt_percentage = 0

        proto_client_company.save()

    def test_save_checks_dividend_withholding_tax_company_no_code(self):
        proto_client_company = CompanyClientFactory.create()
        proto_client_company.dwt_percentage = 0

        proto_client_company.save()

    def test_save_checks_dividend_withholding_tax_company_empty_code(self):
        with pytest.raises(ValidationError):
            proto_client_company = CompanyClientFactory.create()
            proto_client_company.dwt_exemption_code = ""
            proto_client_company.dwt_percentage = 0

            proto_client_company.save()

    def test_save_checks_dividend_withholding_tax_company_wrong_code(
        self, proto_client_company
    ):
        with pytest.raises(ValidationError):
            proto_client_company.dwt_exemption_code = "123"
            proto_client_company.dwt_percentage = 0

            proto_client_company.save()

    def test_save_checks_dividend_withholding_tax_company_percentage_not_0(
        self, proto_client_company
    ):
        with pytest.raises(ValidationError):
            proto_client_company.dwt_exemption_code = "64F(a)"
            proto_client_company.dwt_percentage = 20

            proto_client_company.save()

    def test_new_client_registration_updates_user_info(self):
        group = Group(name=REGISTRATION_ADMIN_GROUP)
        group.save()

        new_user = UserFactory(first_name="", last_name="")
        proto_client_individual = IndividualClientFactory.create(
            user=new_user, channel=Client.CHANNEL_CHOICES.W, zanibal_id=None
        )

        assert (
            proto_client_individual.user.first_name
            == proto_client_individual.juristic_person.contact.first_name
        )
        assert (
            proto_client_individual.user.last_name
            == proto_client_individual.juristic_person.contact.last_name
        )

    def test_new_client_registration_sends_new_account_notification_to_team(self, user):
        group = Group(name=REGISTRATION_ADMIN_GROUP)
        group.save()
        group.user_set.add(user)

        IndividualClientFactory.create(zanibal_id=None)

        assert "A new client has just signed up" in mail.outbox[0].subject

    def test_new_web_client_registration_sends_registration_receipt_email(self):
        group = Group(name=REGISTRATION_ADMIN_GROUP)
        group.save()
        IndividualClientFactory.create(
            channel=Client.CHANNEL_CHOICES.W, zanibal_id=None
        )
        assert any(
            "Thank you for registering!" in email.subject for email in mail.outbox
        )

    def test_client_activation_sends_account_activation_email(self):
        proto_client_individual = IndividualClientFactory.create()

        proto_client_individual.user.is_active = True
        proto_client_individual.user.save()

        proto_client_individual.juristic_person.fica_compliant = True
        proto_client_individual.juristic_person.save()

        proto_client_individual.save()

        assert "account has been activated!" in mail.outbox[0].subject

    def test_client_activation_does_not_send_account_activation_email_for_existing_accounts(
        self
    ):
        proto_client_individual = IndividualClientFactory.create()

        proto_client_individual.user.is_active = True
        proto_client_individual.user.save()

        proto_client_individual.juristic_person.fica_compliant = True
        proto_client_individual.juristic_person.save()

        proto_client_individual.save()

        proto_client_individual.juristic_person.save()  # Simulate another update + save
        proto_client_individual.save()

        assert len(mail.outbox) == 1

    def test_has_been_synced_not_modified_returns_true(self):
        proto_client_company = CompanyClientFactory.create(registry_sync_active=True)
        assert proto_client_company.registry_sync_time is None
        assert proto_client_company.has_been_synced is False

        sync_timestamp = timezone.now()
        proto_client_company.registry_sync_time = sync_timestamp
        proto_client_company.save(update_fields=["registry_sync_time"])

        # Get fresh instance to reset cached property
        proto_client_company = Client.objects.get(id=proto_client_company.id)

        assert proto_client_company.has_been_synced is True

    def test_has_been_synced_self_modified_returns_false(self):
        sync_timestamp = timezone.now()
        proto_client_company = CompanyClientFactory.create(
            registry_sync_active=True, registry_sync_time=sync_timestamp
        )

        proto_client_company.registration_number = "123"
        proto_client_company.save()
        proto_client_company.refresh_from_db()

        assert proto_client_company.has_been_synced is False

    def test_has_been_synced_related_modified(self):
        proto_client_company = CompanyClientFactory.create(registry_sync_active=True)
        proto_client_company.registry_sync_time = proto_client_company.modified
        proto_client_company.save(update_fields=["registry_sync_time"])

        assert proto_client_company.has_been_synced is True

        contact = proto_client_company.juristic_person.contact
        contact.cell_phone = "+27 83 123 4566"
        contact.save()

        # Get fresh instance to reset cached property
        proto_client_company = Client.objects.get(id=proto_client_company.id)
        assert proto_client_company.has_been_synced is False

    def test_get_cash_holdings_client_no_linked_raises_exception(self):
        with pytest.raises(Holdings.DoesNotExist):
            proto_client_company = CompanyClientFactory.build(account_id=None)
            assert proto_client_company._get_cash_holdings()

    def test_get_cash_holdings_returns_cash_holdings(self):
        proto_client_company = CompanyClientFactory.create()
        holdings = HoldingsFactory.create(
            account_id=proto_client_company.account_id, symbol=Holdings.CASH_SYMBOL
        )
        assert proto_client_company._get_cash_holdings() == holdings

    def test_get_security_holdings_client_no_linked_raises_exception(self):
        with pytest.raises(Holdings.DoesNotExist):
            proto_client_company = CompanyClientFactory.build(account_id=None)
            assert proto_client_company._get_security_holdings()

    def test_get_security_holdings_returns_security_holdings(
        self, proto_client_individual_with_holdings
    ):
        security = SecurityFactory.create()

        registry_holdings = HoldingsFactory.create(
            account_id=proto_client_individual_with_holdings.account_id,
            client_id=proto_client_individual_with_holdings.client_id,
            available_security=Decimal(25.00),
            locked_security=Decimal(0.00),
            security_balance=Decimal(25.00),
            security_id=security.id,
            symbol=security.symbol,
        )

        holdings = proto_client_individual_with_holdings._get_security_holdings()
        assert len(holdings) == 2

        holdings = proto_client_individual_with_holdings._get_security_holdings(
            symbols=[security.symbol]
        )
        assert len(holdings) == 1
        assert holdings[security.id].symbol == registry_holdings.symbol

    def test_get_holdings_cash_value_client_not_linked_returns_zero(self):
        proto_client_company = CompanyClientFactory.build(account_id=None)
        assert proto_client_company._get_holdings_cash_value(
            "available_cash"
        ) == Decimal(0.0)

    def test_get_holdings_cash_value_returns_cash_holdings(self):
        proto_client_company = CompanyClientFactory.create()
        holdings = HoldingsFactory.create(
            account_id=proto_client_company.account_id, symbol=Holdings.CASH_SYMBOL
        )
        assert (
            proto_client_company._get_holdings_cash_value("cash_balance")
            == holdings.cash_balance
        )

    def test_get_holdings_security_value_client_not_linked_returns_zero(
        self, proto_client_individual
    ):
        available = proto_client_individual._get_holdings_security_value(
            "available_security"
        )

        assert len(available) == 0

    def test_get_holdings_security_value_returns_security_holdings(
        self, proto_client_individual_with_holdings
    ):
        security = SecurityFactory.create()

        holdings = HoldingsFactory.create(
            account_id=proto_client_individual_with_holdings.account_id,
            client_id=proto_client_individual_with_holdings.client_id,
            available_security=Decimal(25.00),
            locked_security=Decimal(5.00),
            security_balance=Decimal(30.00),
            security_id=security.id,
            symbol=security.symbol,
        )

        available = proto_client_individual_with_holdings._get_holdings_security_value(
            "available_security", symbols=[security.symbol]
        )

        assert len(available) == 1
        assert available[security.id] == holdings.available_security

    def test_cash_balance_returns_correct_amount(self):
        proto_client_company = CompanyClientFactory.create()
        holdings = HoldingsFactory.create(
            account_id=proto_client_company.account_id,
            symbol=Holdings.CASH_SYMBOL,
            available_cash=Decimal(123.45),
            cash_balance=Decimal(123.45),
        )
        deposit = CashInstructionFactory.create(
            client=proto_client_company,
            instruction_type=CashInstruction.TYPE_CHOICES.deposit,
            status=CashInstruction.STATUS_CHOICES.pending,
        )

        withdrawal = CashInstructionFactory.create(
            client=proto_client_company,
            instruction_type=CashInstruction.TYPE_CHOICES.withdraw,
            status=CashInstruction.STATUS_CHOICES.pending,
            amount=-Decimal(10.00),
        )

        assert round(proto_client_company.cash_balance, 2) == round(
            holdings.cash_balance + deposit.amount + withdrawal.amount, 2
        )

    def test_reconciled_holdings_no_new_orders_returns_registry_holdings(self, proto_client_individual_with_holdings):
        assert proto_client_individual_with_holdings.holdings == proto_client_individual_with_holdings.reconciled_holdings

    def test_reconciled_holdings_new_sell_orders_increases_locked_values(self, proto_client_individual_with_holdings):
        holdings = proto_client_individual_with_holdings.holdings
        security_id = list(holdings.keys())[0]
        now = timezone.now()

        new_sell = MarketOrderFactory.create(
            client=proto_client_individual_with_holdings,
            security_id=security_id,
            side=MarketOrder.SIDE_CHOICES.sell,
            order_id="abc",
            quantity=25.00,
            price=10.00,
            quantity_filled=0,
            expire_date=now + timedelta(days=1),
            transact_time=now + timedelta(days=1),
            created=now + timedelta(days=1),
        )

        reconciled_holdings = proto_client_individual_with_holdings.reconciled_holdings
        assert reconciled_holdings[security_id].locked == 75
        assert reconciled_holdings[security_id].available == 25

    def test_registry_cash_available_returns_correct_amount(self):
        proto_client_company = CompanyClientFactory.build()
        HoldingsFactory.create(
            account_id=proto_client_company.account_id,
            symbol=Holdings.CASH_SYMBOL,
            available_cash=Decimal(123.45),
        )
        assert round(proto_client_company.registry_cash_available, 2) == round(
            Decimal(123.45), 2
        )

    def test_registry_security_available_returns_correct_amount(
        self, proto_client_individual_with_holdings
    ):
        security = SecurityFactory.create()

        holdings = HoldingsFactory.create(
            account_id=proto_client_individual_with_holdings.account_id,
            client_id=proto_client_individual_with_holdings.client_id,
            available_security=Decimal(25.00),
            locked_security=Decimal(5.00),
            security_balance=Decimal(30.00),
            security_id=security.id,
            symbol=security.symbol,
        )

        available = proto_client_individual_with_holdings.registry_security_available(
            symbols=[security.symbol]
        )

        assert available[security.id] == holdings.available_security

    def test_registry_cash_locked_returns_negative_amount(self):
        proto_client_company = CompanyClientFactory.build()
        HoldingsFactory.create(
            account_id=proto_client_company.account_id,
            symbol=Holdings.CASH_SYMBOL,
            locked_cash=Decimal(123.45),
        )
        assert round(proto_client_company.registry_cash_locked, 2) == -round(
            Decimal(123.45), 2
        )

    def test_new_buy_orders_sync_up_to_date_returns_no_cash_locked(
        self, proto_client_individual_with_holdings
    ):
        holdings = proto_client_individual_with_holdings.holdings
        security_id = list(holdings.keys())[0]
        now = timezone.now()

        old_buy = MarketOrderFactory.create(
            client=proto_client_individual_with_holdings,
            security_id=security_id,
            side=MarketOrder.SIDE_CHOICES.buy,
            order_id="abc",
            quantity=50.00,
            price=10.00,
            quantity_filled=20,  # Test: this amount has already settled
            expire_date=now + timedelta(days=1),
            transact_time=now - timedelta(days=1),
            created=now - timedelta(days=1),
        )

        assert (
            proto_client_individual_with_holdings.new_buy_orders_cash_locked
            == Decimal(0.00)
        )

    def test_new_buy_orders_new_order_returns_order_cash_locked(
        self, fee_fixtures, proto_client_individual_with_holdings
    ):
        now = timezone.now()
        security_id = list(proto_client_individual_with_holdings.holdings.keys())[0]

        new_buy = MarketOrderFactory.create(
            client=proto_client_individual_with_holdings,
            security_id=security_id,
            side=MarketOrder.SIDE_CHOICES.buy,
            order_id="abc",
            quantity=50.00,
            price=10.00,
            quantity_filled=20,  # Test: this amount has already settled
            expire_date=now + timedelta(days=1),
            transact_time=now + timedelta(days=1),
            created=now + timedelta(days=1),
        )

        assert (
            proto_client_individual_with_holdings.new_buy_orders_cash_locked
            == new_buy.trade_value_estimate
        )

    def test_new_buy_orders_new_order_ignores_cancel_pre_submit_orders(
        self, fee_fixtures, proto_client_individual_with_holdings
    ):
        holdings = proto_client_individual_with_holdings.holdings
        security_id = list(holdings.keys())[0]
        now = timezone.now()

        new_buy_cancelled = MarketOrderFactory.create(
            client=proto_client_individual_with_holdings,
            security_id=security_id,
            side=MarketOrder.SIDE_CHOICES.buy,
            order_id="abc",
            quantity=50.00,
            price=10.00,
            quantity_filled=20,  # Test: this amount has already settled
            expire_date=now + timedelta(days=1),
            transact_time=now + timedelta(days=1),
            created=now + timedelta(days=1),
            status=MarketOrder.STATUS_CHOICES.cancelled_pre_submit,
        )

        assert (
            proto_client_individual_with_holdings.new_buy_orders_cash_locked
            == Decimal(0.00)
        )

    def test_registry_security_locked_returns_correct_amount(
        self, proto_client_individual_with_holdings
    ):
        security = SecurityFactory.create()

        holdings = HoldingsFactory.create(
            account_id=proto_client_individual_with_holdings.account_id,
            client_id=proto_client_individual_with_holdings.client_id,
            available_security=Decimal(25.00),
            locked_security=Decimal(5.00),
            security_balance=Decimal(30.00),
            security_id=security.id,
            symbol=security.symbol,
        )

        available = proto_client_individual_with_holdings.registry_security_locked(
            symbols=[security.symbol]
        )

        assert available[security.id] == holdings.locked_security

    def test_new_sell_orders_securities_locked_returns_0_for_no_holdings(self):
        proto_client_company = CompanyClientFactory.create()
        security = SecurityFactory.create()

        assert proto_client_company.new_sell_orders_securities_locked(
            security_ids=[security.id]
        )[security.id] == Decimal(0.00)

    def test_new_sell_orders_securities_locked_ignores_old_sell_orders(self, proto_client_individual_with_holdings):
        holdings = proto_client_individual_with_holdings.holdings
        security_id = list(holdings.keys())[0]
        now = timezone.now()

        old_sell = MarketOrderFactory.create(
            client=proto_client_individual_with_holdings,
            security_id=security_id,
            side=MarketOrder.SIDE_CHOICES.sell,
            order_id="abc",
            quantity=50.00,
            price=10.00,
            quantity_filled=0,
            expire_date=now + timedelta(days=1),
            transact_time=now - timedelta(days=1),
            created=now - timedelta(days=1),
        )

        assert proto_client_individual_with_holdings.new_sell_orders_securities_locked(
            security_ids=[security_id]
        )[security_id] == Decimal(0.00)

    def test_new_sell_orders_securities_locked_returns_locked_securities(self, proto_client_individual_with_holdings):
        holdings = proto_client_individual_with_holdings.holdings
        security_id = list(holdings.keys())[0]
        now = timezone.now()

        new_sell = MarketOrderFactory.create(
            client=proto_client_individual_with_holdings,
            security_id=security_id,
            side=MarketOrder.SIDE_CHOICES.sell,
            order_id="abc",
            quantity=50.00,
            price=10.00,
            quantity_filled=0,
            status=MarketOrder.STATUS_CHOICES.new,
            expire_date=now + timedelta(days=2),
            transact_time=now + timedelta(days=1),
            created=now + timedelta(days=1),
        )

        assert proto_client_individual_with_holdings.new_sell_orders_securities_locked(
            security_ids=[security_id]
        )[security_id] == Decimal(50.00)

    def test_new_sell_orders_securities_locked_ignores_cancel_pre_submit_orders(self, proto_client_individual_with_holdings):
        holdings = proto_client_individual_with_holdings.holdings
        security_id = list(holdings.keys())[0]
        now = timezone.now()

        new_sell_cancelled = MarketOrderFactory.create(
            client=proto_client_individual_with_holdings,
            security_id=security_id,
            side=MarketOrder.SIDE_CHOICES.sell,
            order_id="abc",
            quantity=50.00,
            price=10.00,
            quantity_filled=0,
            expire_date=now + timedelta(days=1),
            transact_time=now + timedelta(days=1),
            created=now + timedelta(days=1),
            status=MarketOrder.STATUS_CHOICES.cancelled_pre_submit
        )

        assert proto_client_individual_with_holdings.new_sell_orders_securities_locked(
            security_ids=[security_id]
        )[security_id] == Decimal(0.00)

    def test_registry_cash_balance_returns_correct_amount(self):
        proto_client_company = CompanyClientFactory.build()
        HoldingsFactory.create(
            account_id=proto_client_company.account_id,
            symbol=Holdings.CASH_SYMBOL,
            cash_balance=Decimal(123.45),
        )
        assert round(proto_client_company.registry_cash_balance, 2) == round(
            Decimal(123.45), 2
        )

    def test_registry_security_balance_returns_correct_amount(
        self, proto_client_individual_with_holdings
    ):
        security = SecurityFactory.create()

        holdings = HoldingsFactory.create(
            account_id=proto_client_individual_with_holdings.account_id,
            client_id=proto_client_individual_with_holdings.client_id,
            available_security=Decimal(25.00),
            locked_security=Decimal(5.00),
            security_balance=Decimal(30.00),
            security_id=security.id,
            symbol=security.symbol,
        )

        available = proto_client_individual_with_holdings.registry_security_balance(
            symbols=[security.symbol]
        )

        assert available[security.id] == holdings.security_balance

    def test_pending_deposits_returns_correct_amount(self):
        proto_client_company = CompanyClientFactory.create()
        holdings = HoldingsFactory.create(
            account_id=proto_client_company.account_id,
            symbol=Holdings.CASH_SYMBOL,
            available_cash=Decimal(123.45),
            cash_balance=Decimal(123.45),
        )
        deposit = CashInstructionFactory.create(
            client=proto_client_company,
            instruction_type=CashInstruction.TYPE_CHOICES.deposit,
            status=CashInstruction.STATUS_CHOICES.pending,
        )

        assert round(proto_client_company.pending_deposits, 2) == round(
            deposit.amount, 2
        )

    def test_pending_withdrawals_returns_correct_amount(self):
        proto_client_company = CompanyClientFactory.create()
        holdings = HoldingsFactory.create(
            account_id=proto_client_company.account_id,
            symbol=Holdings.CASH_SYMBOL,
            available_cash=Decimal(123.45),
            cash_balance=Decimal(123.45),
        )
        deposit = CashInstructionFactory.create(
            client=proto_client_company,
            instruction_type=CashInstruction.TYPE_CHOICES.deposit,
            status=CashInstruction.STATUS_CHOICES.pending,
        )

        withdrawal = CashInstructionFactory.create(
            client=proto_client_company,
            instruction_type=CashInstruction.TYPE_CHOICES.withdraw,
            status=CashInstruction.STATUS_CHOICES.pending,
            amount=-Decimal(10.00),
        )

        assert round(proto_client_company.pending_withdrawals, 2) == round(
            withdrawal.amount, 2
        )

    def test_cash_available_to_trade(self, fee_fixtures):
        proto_client_company = CompanyClientFactory.create()
        now = timezone.now()

        holdings = HoldingsFactory.create(
            account_id=proto_client_company.account_id,
            symbol=Holdings.CASH_SYMBOL,
            available_cash=Decimal(10_000),
            cash_balance=Decimal(10_000),
            last_update_time=now - timedelta(days=1)
        )

        withdrawal = CashInstructionFactory.create(
            client=proto_client_company,
            instruction_type=CashInstruction.TYPE_CHOICES.withdraw,
            status=CashInstruction.STATUS_CHOICES.pending,
            amount=-Decimal(10.00),
        )

        security = SecurityFactory.create()

        new_buy = MarketOrderFactory.create(
            client=proto_client_company,
            security=security,
            side=MarketOrder.SIDE_CHOICES.buy,
            order_id="abc",
            quantity=50.00,
            price=10.00,
            quantity_filled=20,  # Test: this amount has already settled
            expire_date=now + timedelta(days=1),
            transact_time=now,
            created=now
        )

        assert round(proto_client_company.cash_available_to_trade, 2) == round(
            holdings.available_cash
            + withdrawal.amount
            - new_buy.trade_value_estimate,
            2,
        )

    def test_get_security_holdings_pair_raises_exception_if_invalid_parameters(self):
        with pytest.raises(ValueError):
            proto_client_company = CompanyClientFactory.build()
            proto_client_company._get_security_holdings_pair()

    def test_get_security_holdings_pair_finds_matching_security(self):
        proto_client_company = CompanyClientFactory.build()
        security = SecurityFactory.create()
        holdings = HoldingsFactory.create(
            account_id=proto_client_company.account_id, symbol=security.symbol
        )

        pair = proto_client_company._get_security_holdings_pair(holdings=holdings)
        assert pair[0] == security
        assert pair[1] == holdings

    def test_get_security_holdings_pair_finds_matching_holdings(self):
        proto_client_company = CompanyClientFactory.build()
        security = SecurityFactory.create()
        holdings = HoldingsFactory.create(
            account_id=proto_client_company.account_id, symbol=security.symbol
        )

        pair = proto_client_company._get_security_holdings_pair(security=security)
        assert pair[0] == security
        assert pair[1] == holdings

    def test_get_security_holdings_pair_mismatch_raises_exception(self):
        with pytest.raises(ValueError):
            proto_client_company = CompanyClientFactory.build()
            security = SecurityFactory.create()
            another_security = SecurityFactory.create()
            holdings = HoldingsFactory.create(
                account_id=proto_client_company.account_id, symbol=security.symbol
            )

            proto_client_company._get_security_holdings_pair(
                security=another_security, holdings=holdings
            )

    def test_new_instruction_count_counts_only_new_instructions(self):
        proto_client_company = CompanyClientFactory.create()

        CashInstructionFactory.create(
            client=proto_client_company,
            instruction_type=CashInstruction.TYPE_CHOICES.deposit,
            status=CashInstruction.STATUS_CHOICES.new,
        )

        CashInstructionFactory.create(
            client=proto_client_company,
            instruction_type=CashInstruction.TYPE_CHOICES.deposit,
            status=CashInstruction.STATUS_CHOICES.pending,
        )

        assert proto_client_company.new_instruction_count == 1

    def test_processing_instruction_count_counts_pending_and_processed_instructions(
        self
    ):
        proto_client_company = CompanyClientFactory.create()

        CashInstructionFactory.create(
            client=proto_client_company,
            instruction_type=CashInstruction.TYPE_CHOICES.deposit,
            status=CashInstruction.STATUS_CHOICES.new,
        )

        CashInstructionFactory.create(
            client=proto_client_company,
            instruction_type=CashInstruction.TYPE_CHOICES.deposit,
            status=CashInstruction.STATUS_CHOICES.pending,
        )

        CashInstructionFactory.create(
            client=proto_client_company,
            instruction_type=CashInstruction.TYPE_CHOICES.deposit,
            status=CashInstruction.STATUS_CHOICES.processed,
        )

        assert proto_client_company.processing_instruction_count == 2

    def test_booked_orders_count_returns_correct_quantity(self):
        proto_client_company = CompanyClientFactory.create()
        security = SecurityFactory.create()
        holdings = HoldingsFactory.create(
            account_id=proto_client_company.account_id,
            symbol=security.symbol,
            security_balance=100,
            available_security=90,
            locked_security=10,
        )

        MarketOrderFactory.create(
            client=proto_client_company,
            security=security,
            side=MarketOrder.SIDE_CHOICES.sell,
            status=MarketOrder.STATUS_CHOICES.booked,
            quantity=50,
        )

        MarketOrderFactory.create(
            client=proto_client_company,
            security=security,
            side=MarketOrder.SIDE_CHOICES.sell,
            status=MarketOrder.STATUS_CHOICES.pending,
            quantity=30,
        )

        assert proto_client_company.booked_orders_count == 1

    def test_processing_orders_count_returns_correct_quantity(self):
        proto_client_company = CompanyClientFactory.create()
        security = SecurityFactory.create()
        holdings = HoldingsFactory.create(
            account_id=proto_client_company.account_id,
            symbol=security.symbol,
            security_balance=100,
            available_security=100,
            locked_security=0,
        )

        MarketOrderFactory.create(
            client=proto_client_company,
            security=security,
            side=MarketOrder.SIDE_CHOICES.sell,
            status=MarketOrder.STATUS_CHOICES.booked,
            quantity=50,
        )

        MarketOrderFactory.create(
            client=proto_client_company,
            security=security,
            side=MarketOrder.SIDE_CHOICES.sell,
            status=MarketOrder.STATUS_CHOICES.pending,
            quantity=30,
        )

        assert proto_client_company.processing_orders_count == 1


class TestDocumentTypeModel:
    def test_string_representation_no_client_type(self):
        proto_doc_type = DocumentTypeFactory.create(
            juristic_person_type="", required=False
        )

        assert str(proto_doc_type) == proto_doc_type.type

    def test_string_representation(self):
        proto_doc_type = DocumentTypeFactory.create(required=False)
        juristic_person_type = ContentType.objects.get_for_model(Individual)
        proto_doc_type.juristic_person_type.set([juristic_person_type])

        assert str(proto_doc_type) == f"{proto_doc_type.type} ({juristic_person_type})"

    def test_string_representation_with_filter(self):
        proto_doc_type = DocumentTypeFactory.create(
            juristic_person_type="", required=False, filter_string="date_of_death"
        )
        juristic_person_type = ContentType.objects.get_for_model(Individual)
        proto_doc_type.juristic_person_type.set([juristic_person_type])

        assert (
            str(proto_doc_type)
            == f"{proto_doc_type.type} ({juristic_person_type} if date_of_death)"
        )

    def test_string_representation_required(self):
        proto_doc_type = DocumentTypeFactory.create(
            juristic_person_type="", required=True
        )
        juristic_person_type = ContentType.objects.get_for_model(Individual)
        proto_doc_type.juristic_person_type.set([juristic_person_type])

        assert (
            str(proto_doc_type)
            == f"{proto_doc_type.type} (required) ({juristic_person_type})"
        )


class TestDocumentModel:
    def test_string_representation(self):
        doc = Document(file="bank_statement.pdf")
        assert str(doc) == "bank_statement.pdf"


class TestIdentifierType:
    def test_string_representation(self):
        id_type = IdentifierType(
            type="International passport", luhn_formula_check=False
        )
        assert str(id_type) == "International passport"

        id_type = IdentifierType(type="Identity document", luhn_formula_check=True)
        assert str(id_type) == "Identity document (checked)"

    def test_string_representation_is_default(self):
        id_type = IdentifierType(default=True)
        assert str(id_type) == f"{id_type.type} (default)"

    def test_save_sets_new_default(self):
        proto_new_default = IdentifierTypeFactory.build(
            type="New ID type", default=True
        )
        proto_new_default.save()

        db_id = IdentifierType.objects.get(default=True)
        assert db_id.id == proto_new_default.id

        db_id.delete()

    def test_save_sets_single_default(self):
        IdentifierTypeFactory.create(type="Orig type", default=True)
        new_type = IdentifierTypeFactory.build(type="New type", default=True)

        assert IdentifierType.objects.get(default=True).type == "Orig type"
        new_type.save()
        assert IdentifierType.objects.get(default=True).type == "New type"

    def test_save_sets_first_default(self):
        current_default = IdentifierTypeFactory.create(
            type="Current ID type", default=False
        )

        proto_new_default = IdentifierTypeFactory.build(
            type="New ID type", default=True
        )
        proto_new_default.save()

        db_id = IdentifierType.objects.get(default=True)
        assert db_id.id == proto_new_default.id

        db_id.delete()
        current_default.default = True
        current_default.save()


class TestMarketOrder:
    def test_estimate_buy(self, fee_fixtures):
        order = MarketOrderFactory.build(
            side=MarketOrder.SIDE_CHOICES.buy, quantity=100, price=10
        )

        trade_value = 100 * 10
        brokes = trade_value * 0.60 / 100 * 1.15
        exchange = trade_value * 0.92 / 100 * 1.15
        stt = trade_value * 0.25 / 100

        assert utils.round_decimal(order.trade_value_estimate) == utils.round_decimal(
            Decimal(trade_value + brokes + exchange + stt)
        )

    def test_estimate_sell(self, fee_fixtures):
        order = MarketOrderFactory.build(
            side=MarketOrder.SIDE_CHOICES.sell, quantity=100, price=10
        )

        trade_value = 100 * 10
        brokes = trade_value * 0.60 / 100 * 1.15
        exchange = trade_value * 0.92 / 100 * 1.15

        assert utils.round_decimal(order.trade_value_estimate) == utils.round_decimal(
            Decimal(trade_value - brokes - exchange)
        )

    def test_generate_fix_message_generates_correct_message(self):
        order = MarketOrderFactory.build()
        fix_order = order.generate_fix_message(MsgType.NewOrderSingle, (999, "abc"))

        assert fix_order.Account == order.client.account_id
        assert fix_order.Symbol == order.security.symbol
        assert fix_order.TransactTime is not None
        assert fix_order.ExDestination == order.security.ex_destination
        assert fix_order.SecurityType == order.security.security_type
        assert fix_order[999] == "abc"

    @pytest.mark.skip(
        "Need version 5 of the spec for Argo tag 10037 to make this work."
    )
    def test_update_from_history_updates_status_and_transact_time(self):
        transact_time = timezone.now()
        last_change_time = transact_time + timedelta(seconds=60)  # More recent change

        order = MarketOrderFactory.build(
            status=MarketOrder.STATUS_CHOICES.new,
            transact_time=transact_time.strftime("%Y%m%d-%H:%M:%S.%f")[
                :-3
            ],  # Test using datetime string format
        )

        history = f"5;S;6;3;{MarketOrder.STATUS_CHOICES.filled};{last_change_time.timestamp()};0;47482;54585|"

        order.update_from_history(history)

        assert order.status == MarketOrder.STATUS_CHOICES.filled
        assert order.transact_time == last_change_time

    @pytest.mark.skip(
        "Need version 5 of the spec for Argo tag 10037 to make this work."
    )
    def test_update_from_history_old_does_not_update(self):
        transact_time = timezone.now()
        last_change_time = transact_time - timedelta(seconds=60)  # Change in the past

        order = MarketOrderFactory.build(
            status=MarketOrder.STATUS_CHOICES.pending_cancel,
            transact_time=transact_time,
        )

        history = f"5;S;6;3;{MarketOrder.STATUS_CHOICES.filled};{last_change_time.timestamp()};0;47482;54585|"

        order.update_from_history(history)

        assert order.status == MarketOrder.STATUS_CHOICES.pending_cancel
        assert order.transact_time == transact_time

    def test_clean_no_holdings_fails_validation(self):
        with pytest.raises(ValidationError):
            proto_client_company = CompanyClientFactory.create()
            security = SecurityFactory.create()

            order = MarketOrderFactory.create(
                client=proto_client_company,
                security=security,
                side=MarketOrder.SIDE_CHOICES.sell,
                quantity=50,
                transact_time=timezone.now(),
            )

            order.clean()

    def test_clean_sell_checks_available_quantity(self, fee_fixtures):
        proto_client_company = CompanyClientFactory.create()
        security = SecurityFactory.create()
        now = timezone.now()

        holdings = HoldingsFactory.create(
            account_id=proto_client_company.account_id,
            symbol=security.symbol,
            security_balance=100,
            available_security=100,
            locked_security=0,
            last_update_time=now - timedelta(days=1),
        )

        synced_order = MarketOrderFactory.create(
            client=proto_client_company,
            security=security,
            side=MarketOrder.SIDE_CHOICES.sell,
            quantity=10,
            transact_time=now ,
            created=now
        )

        holdings.locked_security = 10
        holdings.available_security = 90
        holdings.last_update_time = now
        holdings.save()  # Simulate 'pull_holdings' on 'modified' field.

        un_synced_order = MarketOrderFactory.create(
            client=proto_client_company,
            security=security,
            side=MarketOrder.SIDE_CHOICES.sell,
            quantity=90,
            transact_time=now + timedelta(days=1),
            created=now + timedelta(days=1)
        )

        un_synced_order.clean()  # Test no exception

        un_synced_order.quantity = 91

        try:
            un_synced_order.clean()
            assert False  # Should not reach here
        except ValidationError as e:
            assert e
