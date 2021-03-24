import copy
import random
from datetime import datetime, timedelta
from decimal import Decimal
from unittest import mock

import pytest
from django.contrib.auth.models import Group
from django.contrib.contenttypes.models import ContentType
from django.core import mail
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from wtfix.protocol.contextlib import connection, connection_manager

from sharekiosk_backend.auth.factories import GroupFactory
from sharekiosk_backend.auth.utils import REGISTRATION_ADMIN_GROUP
from sharekiosk_backend.core import utils
from sharekiosk_backend.fees import utils as fee_utils
from sharekiosk_backend.market.tests.factories import SecurityFactory
from sharekiosk_backend.registry.tests.factories import PositionFactory, AccountFactory
from sharekiosk_backend.users.tests.factories import UserFactory
from sharekiosk_backend.users import tasks as user_tasks
from ...core.fields import AuditedModelFieldTracker
from .factories import (
    BankAccountFactory,
    BankFixtureFactory,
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
    ResidentialAddressFactory,
    PostalAddressFactory,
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
    group = ClientGroupFactory.create(name="Test group", default=True)
    assert ClientGroup.objects.get(id=get_default_client_group()).name == "Test group"

    group.delete()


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

    @pytest.mark.django_db(transaction=True)
    @pytest.mark.parametrize("field", ["account_number", "account_holder"])
    def test_bank_account_change_sends_notification_email_when_text_fields_changed(
        self, user, broker, worker, request, field
    ):
        broker.join(user_tasks.send_mail.queue_name)

        client = IndividualClientFactory.create(
            juristic_person_individual__fica_compliant=True,
            registry_status=Client.REGISTRY_STATUS_CHOICES.pending,
        )
        request.addfinalizer(client.delete)

        setattr(client.juristic_person_individual.bank_account, field, "teststring")

        worker.join()
        mail.outbox.clear()  # Ignore irrelevant emails on test initialization

        client.juristic_person_individual.bank_account.save()

        broker.join(user_tasks.send_mail.queue_name)
        worker.join()

        assert len(mail.outbox) == 1
        assert "Bank account details changed" in mail.outbox[0].subject

    @pytest.mark.django_db(transaction=True)
    def test_bank_account_change_sends_notification_email_when_bank_name_changed(
        self, user, broker, worker, request
    ):
        broker.join(user_tasks.send_mail.queue_name)

        client = IndividualClientFactory.create(
            juristic_person_individual__fica_compliant=True,
            registry_status=Client.REGISTRY_STATUS_CHOICES.pending,
        )
        request.addfinalizer(client.delete)

        bank = BankFixtureFactory.create()
        bank.save()

        client.juristic_person_individual.bank_account.bank_name_id = bank.id

        worker.join()
        mail.outbox.clear()  # Ignore irrelevant emails on test initialization

        client.juristic_person_individual.bank_account.save()

        broker.join(user_tasks.send_mail.queue_name)
        worker.join()

        assert len(mail.outbox) == 1
        assert "Bank account details changed" in mail.outbox[0].subject

    @pytest.mark.django_db(transaction=True)
    def test_bank_account_change_sends_notification_email_when_bank_changed(
        self, user, broker, worker, request
    ):
        broker.join(user_tasks.send_mail.queue_name)

        client = IndividualClientFactory.create(
            juristic_person_individual__fica_compliant=True,
            registry_status=Client.REGISTRY_STATUS_CHOICES.pending,
        )
        request.addfinalizer(client.delete)

        bank_account = BankAccountFactory.create()
        client.juristic_person_individual.bank_account_id = bank_account.id

        worker.join()
        mail.outbox.clear()  # Ignore irrelevant emails on test initialization

        client.juristic_person_individual.save()

        broker.join(user_tasks.send_mail.queue_name)
        worker.join()

        assert len(mail.outbox) == 1
        assert "Bank account details changed" in mail.outbox[0].subject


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

    @pytest.mark.parametrize(
        "address_factory", [ResidentialAddressFactory, PostalAddressFactory]
    )
    def test_is_hashable_issue_241(self, address_factory):
        # See: https://github.com/pallidus-fintech/sharekiosk_backend/issues/241
        address = address_factory.create()
        try:
            hash(address)
        except TypeError:
            pytest.fail(
                f"Model '{address_factory._meta.factory._meta.model.__name__}' is not hashable!"
            )


class TestCashInstruction:
    @pytest.mark.parametrize(
        "status_choice", [choice[0] for choice in CashInstruction.STATUS_CHOICES]
    )
    @pytest.mark.django_db
    def test_validate_state_transition_valid_status_does_not_raise_validation_error(
        self, status_choice, request
    ):
        instruction = CashInstructionFactory.create(
            type=CashInstruction.TYPE_CHOICES.deposit,
            status=CashInstruction.STATUS_CHOICES.new,
        )
        request.addfinalizer(instruction.delete)

        instruction.status = status_choice
        instruction._validate_state_transition()

    def test_validate_state_transition_on_first_save_is_no_op(self):
        instruction = CashInstructionFactory.build(
            type=CashInstruction.TYPE_CHOICES.deposit,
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
    @pytest.mark.django_db
    def test_validate_state_transition_raises_validation_errors_for_invalid_state_transitions(
        self, status_choice, request
    ):
        try:
            instruction = CashInstructionFactory.create(
                type=CashInstruction.TYPE_CHOICES.deposit,
                status=CashInstruction.STATUS_CHOICES.pending,
            )
            request.addfinalizer(instruction.delete)

            instruction.status = status_choice
            instruction._validate_state_transition()

            pytest.fail("Did not raise exception!")
        except ValidationError as e:
            assert e.code == "status_change_not_new"

    @pytest.mark.django_db(transaction=True)
    def test_validate_available_cash_raises_validation_error_if_insufficient_funds_for_withdrawal(
        self, client_individual_with_account_and_positions
    ):
        try:
            instruction = CashInstructionFactory.build(
                account=client_individual_with_account_and_positions.account,
                type=CashInstruction.TYPE_CHOICES.withdraw,
                amount=Decimal(-101.00),
            )
            instruction._validate_available_cash()

            pytest.fail("Did not raise exception!")
        except ValidationError as e:
            assert "Withdrawal request exceeds cash available" in e.messages[0]

    @pytest.mark.django_db(transaction=True)
    def test_new_instruction_sends_instruction_receipt_email(self, broker, worker):
        broker.join(user_tasks.send_mail.queue_name)

        account = AccountFactory.create()

        worker.join()
        mail.outbox.clear()

        instruction = CashInstructionFactory.build(
            account=account,
            type=CashInstruction.TYPE_CHOICES.deposit,
            status=CashInstruction.STATUS_CHOICES.new,
        )

        instruction.save()

        worker.join()

        assert len(mail.outbox) == 1
        assert "New cash instruction received" in mail.outbox[0].subject

    @pytest.mark.django_db(transaction=True)
    def test_edit_new_does_not_send_instruction_receipt_email(self, broker, worker):
        broker.join(user_tasks.send_mail.queue_name)

        instruction = CashInstructionFactory.create(
            type=CashInstruction.TYPE_CHOICES.deposit,
            status=CashInstruction.STATUS_CHOICES.new,
        )

        worker.join()
        mail.outbox.clear()

        instruction.amount = Decimal(10.00)
        instruction.save()

        worker.join()

        assert len(mail.outbox) == 0

    @pytest.mark.django_db(transaction=True)
    def test_new_reconciled_deposit_sends_deposit_completed_email(self, broker, worker):
        broker.join(user_tasks.send_mail.queue_name)

        instruction = CashInstructionFactory.create(
            type=CashInstruction.TYPE_CHOICES.deposit,
            status=CashInstruction.STATUS_CHOICES.new,
        )

        worker.join()
        mail.outbox.clear()

        instruction.status = CashInstruction.STATUS_CHOICES.reconciled
        instruction.save()

        worker.join()

        assert len(mail.outbox) == 1
        assert "New funds have been allocated to your account" in mail.outbox[0].subject

    @pytest.mark.django_db
    def test_new_reconciled_does_not_sends_deposit_completed_email_for_withdrawals(
        self,
        client_individual_with_account_and_positions,
        broker,
        worker,
        request,
    ):
        broker.join(user_tasks.send_mail.queue_name)

        instruction = CashInstructionFactory.create(
            account=client_individual_with_account_and_positions.account,
            type=CashInstruction.TYPE_CHOICES.withdraw,
            status=CashInstruction.STATUS_CHOICES.new,
            amount=Decimal(10.00),
        )
        request.addfinalizer(instruction.delete)

        worker.join()
        mail.outbox.clear()

        instruction.status = CashInstruction.STATUS_CHOICES.reconciled
        instruction.save()

        worker.join()

        assert len(mail.outbox) == 0

    def test_set_amount_sign_changes_sign_to_match_instruction_type(self):
        instruction = CashInstructionFactory.build(
            type=CashInstruction.TYPE_CHOICES.deposit,
            amount=Decimal(-100.00),
        )
        instruction._set_amount_sign()
        assert instruction.amount == Decimal(100.00)

        instruction.type = CashInstruction.TYPE_CHOICES.withdraw
        instruction._set_amount_sign()
        assert instruction.amount == Decimal(-100.00)


class TestClientGroup:
    def test_string_representation(self):
        group = ClientGroupFactory.build(name="Some group")

        assert str(group) == "Some group"

    def test_string_representation_default(self):
        group = ClientGroupFactory.build(name="Some group", default=True)

        assert str(group) == "Some group (default)"

    def test_save_sets_single_default(self):
        orig_group = ClientGroupFactory.create(name="Orig group", default=True)
        new_group = ClientGroupFactory.build(name="New group", default=True)

        assert ClientGroup.objects.get(default=True).name == "Orig group"
        new_group.save()
        assert ClientGroup.objects.get(default=True).name == "New group"

        orig_group.delete()
        new_group.delete()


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

    def test_clean_no_phone_or_email_raises_validation_error(self):
        try:
            nok = AlternateContact(name="Jane Doe", relationship="Wife", phone="")
            nok.clean()

            pytest.fail("Did not raise exception!")
        except ValidationError as e:
            assert e.code == "no_phone_or_email"


class TestIndividualModel:
    def test_string_representation(self):
        contact = Contact(first_name="John", last_name="Doe")
        individual = Individual(contact=contact)
        assert str(individual) == individual.contact.get_full_name()

    def test_clean_invalid_id(self):
        try:
            id_type = IdentifierTypeFactory.build(luhn_formula_check=True)

            individual = Individual(
                identifier_type=id_type,
                identifier="7733175014085",
                nationality="ZA",
            )

            individual.clean()

            pytest.fail("Did not raise exception!")
        except ValidationError as e:
            assert e.code == "invalid_id_date"

    def test_check_identifier(self):
        id_type = IdentifierTypeFactory.build(luhn_formula_check=True)

        individual = Individual(
            identifier_type=id_type, identifier="7703175014085", nationality="ZA"
        )

        individual._check_identifier()

    def test_check_identifier_too_short(self):
        try:
            id_type = IdentifierTypeFactory.build(luhn_formula_check=True)

            individual = Individual(
                identifier_type=id_type, identifier="123", nationality="ZA"
            )

            individual._check_identifier()

            pytest.fail("Did not raise exception!")
        except ValidationError as e:
            assert e.code == "invalid_id"

    def test_check_identifier_invalid_date(self):
        try:
            id_type = IdentifierTypeFactory.build(luhn_formula_check=True)

            individual = Individual(
                identifier_type=id_type,
                identifier="7713175014085",
                nationality="ZA",
            )

            individual._check_identifier()

            pytest.fail("Did not raise exception!")
        except ValidationError as e:
            assert e.code == "invalid_id_date"

    def test_check_identifier_invalid_number(self):
        try:
            id_type = IdentifierTypeFactory.build(luhn_formula_check=True)

            individual = Individual(
                identifier_type=id_type,
                identifier="7703175114085",
                nationality="ZA",
            )

            individual._check_identifier()

            pytest.fail("Did not raise exception!")
        except ValidationError as e:
            assert e.code == "luhn_check_failure"

    def test_prefix_deceased(self):
        individual = IndividualFactory.build()
        assert individual.is_deceased is False
        assert individual.name_prefix == ""

        individual.date_of_death = datetime.strftime(timezone.now(), "%Y-%m-%d")

        assert individual.is_deceased is True
        assert individual.name_prefix.lower().startswith("estate late")

    def test_remove_duplicate_deceased_prefix(self):
        contact = Contact(first_name="Estate Late John", last_name="Doe")
        individual = Individual(contact=contact)

        assert individual.is_deceased is False
        assert individual.get_full_name() == "John Doe"

        individual.date_of_death = datetime.strftime(timezone.now(), "%Y-%m-%d")

        assert individual.is_deceased is True
        assert individual.get_full_name() == "Estate Late: John Doe"

    def test_prefix_insolvent(self):
        individual = IndividualFactory.build()
        assert individual.is_insolvent is False
        assert individual.name_prefix == ""

        individual.date_of_insolvency = datetime.strftime(timezone.now(), "%Y-%m-%d")

        assert individual.is_insolvent is True
        assert individual.name_prefix.lower().startswith("insolvent estate")

    def test_prefix_all(self):
        individual = IndividualFactory.build()

        individual.date_of_death = datetime.strftime(timezone.now(), "%Y-%m-%d")
        individual.date_of_insolvency = datetime.strftime(timezone.now(), "%Y-%m-%d")

        assert (
            "estate late" in individual.name_prefix.lower()
            and "insolvent estate" in individual.name_prefix.lower()
        )


class TestJuristicPersonModel:
    def test_get_documents_by_status(self, client_individual_with_docs):
        assert (
            len(client_individual_with_docs.juristic_person.get_documents_by_status([]))
            == 2
        )
        assert (
            len(
                client_individual_with_docs.juristic_person.get_documents_by_status(
                    [Document.STATUS_CHOICES.N]
                )
            )
            == 1
        )

    def test_get_outstanding_document_types_required(self, client_individual_with_docs):
        assert (
            len(
                client_individual_with_docs.juristic_person.get_outstanding_document_types()
            )
            == 1
        )

    def test_get_outstanding_document_types_ignores_rejected_docs(
        self, client_individual_with_docs
    ):
        doc = client_individual_with_docs.juristic_person.documents.first()
        doc.status = Document.STATUS_CHOICES.R
        doc.save()

        assert (
            len(
                client_individual_with_docs.juristic_person.get_outstanding_document_types()
            )
            == 2
        )

    def test_get_outstanding_document_types_optional(self, client_individual_with_docs):
        bank_doc = DocumentType.objects.get(type="Bank account")
        bank_doc.required = False
        bank_doc.save()

        assert (
            len(
                client_individual_with_docs.juristic_person.get_outstanding_document_types()
            )
            == 0
        )

    def test_get_outstanding_document_types_filter_no_match(
        self, client_individual_with_docs
    ):
        DocumentTypeFactory.create(
            type="Executor letter",
            required=True,
            juristic_person_type="",
            filter_string="date_of_death",
        )

        assert (
            len(
                client_individual_with_docs.juristic_person.get_outstanding_document_types()
            )
            == 1
        )

    def test_get_outstanding_document_types_filter_not_none(
        self, client_individual_with_docs
    ):
        DocumentTypeFactory.create(
            type="Executor letter",
            required=True,
            juristic_person_type="",
            filter_string="date_of_death",
        )
        client_individual_with_docs.juristic_person_individual.date_of_death = (
            timezone.now()
        )
        client_individual_with_docs.juristic_person_individual.save()

        assert (
            len(
                client_individual_with_docs.juristic_person.get_outstanding_document_types()
            )
            == 2
        )

    def test_get_outstanding_document_types_filter_equals_value(
        self, client_individual_with_docs
    ):
        DocumentTypeFactory.create(
            type="Foreign co. docs",
            required=True,
            juristic_person_type="",
            filter_string="resident_status=N",
        )
        client_individual_with_docs.juristic_person_individual.save()

        assert (
            len(
                client_individual_with_docs.juristic_person.get_outstanding_document_types()
            )
            == 1
        )

        client_individual_with_docs.juristic_person_individual.resident_status = "N"
        client_individual_with_docs.juristic_person_individual.save()

        assert (
            len(
                client_individual_with_docs.juristic_person.get_outstanding_document_types()
            )
            == 2
        )


class TestJuristicPersonMixin:
    def test_type_individual(self, client_individual):
        assert client_individual.type == Individual._meta.verbose_name.title().lower()

    def test_type_company(self, client_company):
        assert client_company.type == Company._meta.verbose_name.title().lower()

    def test_type_trust(self, client_trust):
        assert client_trust.type == Trust._meta.verbose_name.title().lower()

    def test_type_invalid(self, client_individual):
        try:
            client_individual.juristic_person_individual = None
            client_individual.juristic_person_company = None

            client_individual.type

            pytest.fail("Did not raise exception!")
        except ValidationError as e:
            assert e.code == "invalid_juristic_person"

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

    def test_juristic_person(self, client_company, client_individual, client_trust):
        assert (
            client_company.juristic_person.get_full_name()
            == client_company.juristic_person_company.get_full_name()
        )

        assert (
            client_individual.juristic_person.get_full_name()
            == client_individual.juristic_person_individual.get_full_name()
        )

        assert (
            client_trust.juristic_person.get_full_name()
            == client_trust.juristic_person_trust.get_full_name()
        )

    def test_juristic_person_none_raises_exception(self, client_individual):
        try:
            client_individual.juristic_person_individual = None

            client_individual.juristic_person

            pytest.fail("Did not raise exception!")
        except ValidationError as e:
            assert e.code == "invalid_juristic_person"

    def test_juristic_person_setter_individual(self, client_individual):
        client_individual.juristic_person = None
        new_person = IndividualFactory.create()

        client_individual.juristic_person = new_person
        assert (
            client_individual.juristic_person.get_full_name()
            == new_person.get_full_name()
        )

        assert client_individual.type == "individual"

    def test_juristic_person_setter_company(self, client_company):
        client_company.juristic_person = None
        new_company = CompanyFactory.create()

        client_company.juristic_person = new_company
        assert (
            client_company.juristic_person.get_full_name()
            == new_company.get_full_name()
        )

        assert client_company.type == "company"

    def test_juristic_person_setter_trust(self, client_trust):
        client_trust.juristic_person = None
        new_trust = TrustFactory.create()

        client_trust.juristic_person = new_trust
        assert client_trust.juristic_person.get_full_name() == new_trust.get_full_name()

        assert client_trust.type == "trust"

    def test_juristic_person_setter_invalid(self, client_individual):
        try:
            client_individual.juristic_person = ""

            pytest.fail("Did not raise exception!")
        except ValidationError as e:
            assert e.code == "invalid_juristic_person"

    def test_juristic_person_setter_none(self, client_individual):
        try:
            assert client_individual.juristic_person is not None
            client_individual.juristic_person = None
            client_individual.juristic_person

            pytest.fail("Did not raise exception!")
        except ValidationError as e:
            assert e.code == "invalid_juristic_person"

    def test_is_individual(self, client_individual):
        assert client_individual.is_individual
        assert not client_individual.is_company

    def test_is_company(self, client_company):
        assert not client_company.is_individual
        assert client_company.is_company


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
    def test_client_get_absolute_url(self, client_individual):
        assert (
            client_individual.get_absolute_url()
            == f"/clients/{client_individual.uuid}/"
        )

    def test_get_short_name_individual(self, client_individual):
        assert (
            client_individual.get_short_name()
            == client_individual.juristic_person_individual.contact.first_name
        )

    def test_get_short_name_company(self, client_company):

        assert (
            client_company.get_short_name()
            == client_company.juristic_person_company.name
        )

    def test_get_short_name_trust(self, client_trust):

        assert (
            client_trust.get_short_name()
            == f"{client_trust.juristic_person_trust.name} Trust"
        )

    def test_get_full_name_individual(self, client_individual):
        assert (
            client_individual.get_full_name()
            == client_individual.juristic_person_individual.get_full_name()
        )

    def test_get_full_name_company(
        self,
    ):
        client_company = CompanyClientFactory.build()
        assert (
            client_company.get_full_name()
            == client_company.juristic_person_company.name
        )

    def test_get_full_name_trust(
        self,
    ):
        client_trust = CompanyClientFactory.build()
        assert client_trust.get_full_name() == client_trust.juristic_person_company.name

    def test_string_representation(self):
        account = AccountFactory.create()
        assert (
            str(account.client)
            == f"{account.client.juristic_person_individual.get_full_name()}"
        )

    def test_get_absolute_url(self, client_individual):
        assert (
            client_individual.get_absolute_url()
            == f"/clients/{client_individual.uuid}/"
        )

    def test_save_checks_juristic_person_is_set(self, client_individual):
        try:
            client_individual.juristic_person = None
            client_individual.save()

            pytest.fail("Did not raise exception!")
        except ValidationError as e:
            assert e.code == "invalid_juristic_person"

    def test_save_checks_dividend_withholding_tax_individual(self):
        client_individual = IndividualClientFactory.create()
        client_individual.dwt_exemption_code = ""
        client_individual.dwt_percentage = Client.DEFAULT_DWT_PERCENTAGE

        client_individual.save()

    def test_save_checks_dividend_withholding_tax_individual_percentage_not_20(
        self, client_individual
    ):
        try:
            client_individual.dwt_exemption_code = ""
            client_individual.dwt_percentage = 0
            client_individual.save()

            pytest.fail("Did not raise exception!")
        except ValidationError as e:
            assert "dwt_exemption_code" in e.error_dict

    @pytest.mark.django_db(transaction=True)
    def test_new_client_registration_updates_user_info(self):
        group = GroupFactory.create(name=REGISTRATION_ADMIN_GROUP)

        new_user = UserFactory.create(first_name="", last_name="")
        client_individual = IndividualClientFactory.create(
            user=new_user, channel=Client.CHANNEL_CHOICES.W
        )

        assert (
            client_individual.user.first_name
            == client_individual.juristic_person.contact.first_name
        )
        assert (
            client_individual.user.last_name
            == client_individual.juristic_person.contact.last_name
        )

        group.delete()

    @pytest.mark.django_db(transaction=True)
    def test_new_client_registration_sends_new_account_notification_to_team(
        self, user, broker, worker
    ):
        broker.join(user_tasks.send_mail.queue_name)

        try:
            group = Group.objects.get(name=REGISTRATION_ADMIN_GROUP)
        except Group.DoesNotExist:
            group = GroupFactory.create(name=REGISTRATION_ADMIN_GROUP)

        group.user_set.add(user)

        worker.join()
        mail.outbox.clear()

        client = IndividualClientFactory.create()

        worker.join()

        assert (
            f"Woohoo! {client.get_full_name()} has just signed up"
            in mail.outbox[1].subject
        )

        group.delete()

    @pytest.mark.django_db(transaction=True)
    def test_new_web_client_registration_sends_registration_receipt_email(
        self, broker, worker
    ):
        broker.join(user_tasks.send_mail.queue_name)

        try:
            group = Group.objects.get(name=REGISTRATION_ADMIN_GROUP)
        except Group.DoesNotExist:
            group = GroupFactory.create(name=REGISTRATION_ADMIN_GROUP)

        IndividualClientFactory.create(channel=Client.CHANNEL_CHOICES.W)

        worker.join()

        assert any(
            "Thank you for registering!" in email.subject for email in mail.outbox
        )

        group.delete()

    @pytest.mark.django_db(transaction=True)
    def test_client_activation_via_registry_approval_sends_account_activation_email(
        self, broker, worker
    ):
        broker.join(user_tasks.send_mail.queue_name)

        client_individual = IndividualClientFactory.create(
            juristic_person_individual__fica_compliant=True
        )

        worker.join()
        mail.outbox.clear()  # Ignore account activation emails on test initialization

        client_individual.registry_status = Client.REGISTRY_STATUS_CHOICES.approved
        # Make test independent of time at which it is run
        with mock.patch(
            "sharekiosk_backend.clients.models.Client._trigger_registry_sync",
            return_value=None,
        ):
            client_individual.save()

        broker.join(user_tasks.send_mail.queue_name)
        worker.join()

        assert "account has been activated!" in mail.outbox[0].subject

    @pytest.mark.django_db(transaction=True)
    def test_client_activation_does_not_send_account_activation_email_for_existing_accounts(
        self, broker, worker
    ):
        broker.join(user_tasks.send_mail.queue_name)
        client_individual = IndividualClientFactory.create()

        worker.join()
        mail.outbox.clear()  # Ignore account activation emails on test initialization

        client_individual.juristic_person.fica_compliant = True
        client_individual.juristic_person.save()

        client_individual.save()

        client_individual.juristic_person.save()  # Simulate another update + save
        client_individual.save()

        worker.join()

        assert len(mail.outbox) == 0

    @pytest.mark.django_db(transaction=True)
    def test_client_registry_approval_sends_account_approval_email(
        self, user, broker, worker
    ):
        broker.join(user_tasks.send_mail.queue_name)

        client_individual = IndividualClientFactory.create(
            juristic_person_individual__fica_compliant=True,
            registry_status=Client.REGISTRY_STATUS_CHOICES.pending,
        )

        try:
            group = Group.objects.get(name=REGISTRATION_ADMIN_GROUP)
        except Group.DoesNotExist:
            group = GroupFactory.create(name=REGISTRATION_ADMIN_GROUP)

        group.user_set.add(user)

        worker.join()
        mail.outbox.clear()  # Ignore account activation emails on test initialization

        client_individual.registry_status = Client.REGISTRY_STATUS_CHOICES.approved

        # Make test independent of time at which it is run
        with mock.patch(
            "sharekiosk_backend.clients.models.Client._trigger_registry_sync",
            return_value=None,
        ):
            client_individual.save()

        broker.join(user_tasks.send_mail.queue_name)
        worker.join()

        assert (
            f"New registry account approval: {client_individual.get_full_name()}"
            in mail.outbox[1].subject
        )

        group.delete()

    @pytest.mark.django_db(transaction=True)
    def test_client_registry_approval_does_not_send_account_approval_email_for_existing_accounts(
        self, broker, worker
    ):
        broker.join(user_tasks.send_mail.queue_name)

        # Make test independent of time at which it is run
        with mock.patch(
            "sharekiosk_backend.clients.models.Client._trigger_registry_sync",
            return_value=None,
        ):
            client_individual = IndividualClientFactory.create(
                juristic_person_individual__fica_compliant=True,
                registry_status=Client.REGISTRY_STATUS_CHOICES.approved,
            )

            worker.join()
            mail.outbox.clear()  # Ignore account activation emails on test initialization

            client_individual.save()  # Simulate another save of existing account.

            broker.join(user_tasks.send_mail.queue_name)
            worker.join()

            assert len(mail.outbox) == 0

    @pytest.mark.django_db(transaction=True)
    def test_has_been_synced_not_modified_returns_true(self):
        client_company = CompanyClientFactory.create(registry_sync_active=True)
        assert client_company.registry_sync_time is None
        assert client_company.has_been_synced is False

        sync_timestamp = timezone.now()
        client_company.registry_sync_time = sync_timestamp
        client_company.save(update_fields=["registry_sync_time"])

        # Get fresh instance to reset cached property
        client_company.refresh_from_db()

        assert client_company.has_been_synced is True

    def test_has_been_synced_self_modified_returns_false(self):
        sync_timestamp = timezone.now()
        client_company = CompanyClientFactory.create(
            registry_sync_active=True, registry_sync_time=sync_timestamp
        )

        client_company.registration_number = "123"
        client_company.save()
        client_company.refresh_from_db()

        assert client_company.has_been_synced is False

    def test_has_been_synced_related_modified(self):
        client_company = CompanyClientFactory.create(registry_sync_active=True)
        client_company.registry_sync_time = client_company.modified
        client_company.save(update_fields=["registry_sync_time"])

        assert client_company.has_been_synced is True

        contact = client_company.juristic_person.contact
        contact.cell_phone = "+27 83 123 4566"
        contact.save()

        # Get fresh instance to reset cached property
        client_company = Client.objects.get(id=client_company.id)
        assert client_company.has_been_synced is False

    @pytest.mark.django_db
    def test_cash_balance_returns_correct_amount(self):
        account = AccountFactory.create(
            available=Decimal(123.45),
            balance=Decimal(123.45),
        )

        deposit = CashInstructionFactory.create(
            account_id=account.id,
            type=CashInstruction.TYPE_CHOICES.deposit,
            status=CashInstruction.STATUS_CHOICES.pending,
        )

        withdrawal = CashInstructionFactory.create(
            account_id=account.id,
            type=CashInstruction.TYPE_CHOICES.withdraw,
            status=CashInstruction.STATUS_CHOICES.pending,
            amount=-Decimal(10.00),
        )

        assert round(account.client.cash_balance, 2) == round(
            account.balance + deposit.amount + withdrawal.amount, 2
        )

    @pytest.mark.django_db
    def test_registry_cash_available_returns_correct_amount(self):
        account = AccountFactory.create(available=Decimal(123.45))
        assert round(account.available, 2) == round(Decimal(123.45), 2)

    def test_registry_cash_balance_returns_correct_amount(self):
        account = AccountFactory.create(balance=Decimal(123.45))
        assert round(account.balance, 2) == round(Decimal(123.45), 2)

    def test_pending_deposits_returns_correct_amount(self):
        account = AccountFactory.create(
            available=Decimal(123.45),
            balance=Decimal(123.45),
        )
        deposit = CashInstructionFactory.create(
            account=account,
            type=CashInstruction.TYPE_CHOICES.deposit,
            status=CashInstruction.STATUS_CHOICES.pending,
        )

        assert round(account.client.pending_deposits, 2) == round(deposit.amount, 2)

    def test_pending_withdrawals_returns_correct_amount(self):
        account = AccountFactory.create(
            available=Decimal(123.45),
            balance=Decimal(123.45),
        )
        CashInstructionFactory.create(  # Deposit
            account=account,
            type=CashInstruction.TYPE_CHOICES.deposit,
            status=CashInstruction.STATUS_CHOICES.pending,
        )

        withdrawal = CashInstructionFactory.create(
            account=account,
            type=CashInstruction.TYPE_CHOICES.withdraw,
            status=CashInstruction.STATUS_CHOICES.pending,
            amount=-Decimal(10.00),
        )

        assert round(account.client.pending_withdrawals, 2) == round(
            withdrawal.amount, 2
        )

    def test_cash_available_to_trade(self, fee_fixtures):
        now = timezone.now()

        account = AccountFactory.create(
            available=Decimal(10000),
            balance=Decimal(10000),
            last_update_time=now - timedelta(days=1),
        )

        withdrawal = CashInstructionFactory.create(
            account=account,
            type=CashInstruction.TYPE_CHOICES.withdraw,
            status=CashInstruction.STATUS_CHOICES.pending,
            amount=-Decimal(10.00),
        )

        security = SecurityFactory.create()

        new_buy = MarketOrderFactory.create(
            account=account,
            security=security,
            side=MarketOrder.SIDE_CHOICES.buy,
            status=MarketOrder.STATUS_CHOICES.new,
            order_id="abc",
            quantity=50.00,
            price=10.00,
            quantity_filled=20,  # Test: this amount has already settled
            expire_date=now + timedelta(days=1),
            transact_time=now,
            created=now,
        )

        assert utils.round_decimal(
            account.client.cash_available_to_trade
        ) == utils.round_decimal(
            account.available + withdrawal.amount - new_buy.trade_value_estimate
        )

    def test_new_instruction_count_counts_only_new_instructions(self):
        account = AccountFactory.create()

        CashInstructionFactory.create(
            account=account,
            type=CashInstruction.TYPE_CHOICES.deposit,
            status=CashInstruction.STATUS_CHOICES.new,
        )

        CashInstructionFactory.create(
            account=account,
            type=CashInstruction.TYPE_CHOICES.deposit,
            status=CashInstruction.STATUS_CHOICES.pending,
        )

        assert account.client.new_instruction_count == 1

    def test_processing_instruction_count_counts_pending_and_processed_instructions(
        self,
    ):
        account = AccountFactory.create()

        CashInstructionFactory.create(
            account=account,
            type=CashInstruction.TYPE_CHOICES.deposit,
            status=CashInstruction.STATUS_CHOICES.new,
        )

        CashInstructionFactory.create(
            account=account,
            type=CashInstruction.TYPE_CHOICES.deposit,
            status=CashInstruction.STATUS_CHOICES.pending,
        )

        CashInstructionFactory.create(
            account=account,
            type=CashInstruction.TYPE_CHOICES.deposit,
            status=CashInstruction.STATUS_CHOICES.processed,
        )

        assert account.client.processing_instruction_count == 2

    def test_booked_orders_count_returns_correct_quantity(self, fee_fixtures):
        account = AccountFactory.create()
        security = SecurityFactory.create()

        PositionFactory.create(
            account=account,
            symbol=security.symbol,
            balance=100,
            available=90,
            locked=10,
        )

        MarketOrderFactory.create(
            account=account,
            security=security,
            side=MarketOrder.SIDE_CHOICES.sell,
            status=MarketOrder.STATUS_CHOICES.booked,
            quantity=50,
        )

        MarketOrderFactory.create(
            account=account,
            security=security,
            side=MarketOrder.SIDE_CHOICES.sell,
            status=MarketOrder.STATUS_CHOICES.pending,
            quantity=30,
        )

        assert account.client.booked_orders_count == 1

    def test_processing_orders_count_returns_correct_quantity(self, fee_fixtures):
        account = AccountFactory.create()
        security = SecurityFactory.create()

        PositionFactory.create(
            account=account,
            symbol=security.symbol,
            balance=100,
            available=100,
            locked=0,
        )

        MarketOrderFactory.create(
            account=account,
            security=security,
            side=MarketOrder.SIDE_CHOICES.sell,
            status=MarketOrder.STATUS_CHOICES.booked,
            quantity=50,
        )

        MarketOrderFactory.create(
            account=account,
            security=security,
            side=MarketOrder.SIDE_CHOICES.sell,
            status=MarketOrder.STATUS_CHOICES.pending,
            quantity=30,
        )

        assert account.client.processing_orders_count == 1


class TestDocumentTypeModel:
    def test_string_representation_no_client_type(self):
        doc_type = DocumentTypeFactory.create(juristic_person_type="", required=False)

        assert str(doc_type) == doc_type.type

    def test_string_representation(self):
        doc_type = DocumentTypeFactory.create(required=False)
        juristic_person_type = ContentType.objects.get_for_model(Individual)
        doc_type.juristic_person_type.set([juristic_person_type])

        assert str(doc_type) == f"{doc_type.type} ({juristic_person_type})"

    def test_string_representation_with_filter(self):
        doc_type = DocumentTypeFactory.create(
            juristic_person_type="", required=False, filter_string="date_of_death"
        )
        juristic_person_type = ContentType.objects.get_for_model(Individual)
        doc_type.juristic_person_type.set([juristic_person_type])

        assert (
            str(doc_type)
            == f"{doc_type.type} ({juristic_person_type} if date_of_death)"
        )

    def test_string_representation_required(self):
        doc_type = DocumentTypeFactory.create(juristic_person_type="", required=True)
        juristic_person_type = ContentType.objects.get_for_model(Individual)
        doc_type.juristic_person_type.set([juristic_person_type])

        assert str(doc_type) == f"{doc_type.type} (required) ({juristic_person_type})"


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
        new_default = IdentifierTypeFactory.build(type="New ID type", default=True)
        new_default.save()

        db_id = IdentifierType.objects.get(default=True)
        assert db_id.id == new_default.id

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

        new_default = IdentifierTypeFactory.build(type="New ID type", default=True)
        new_default.save()

        db_id = IdentifierType.objects.get(default=True)
        assert db_id.id == new_default.id

        db_id.delete()
        current_default.default = True
        current_default.save()


class TestMarketOrder:
    def test_trade_value_estimate_buy(self, fee_fixtures):
        quantity = random.randrange(5_000_000)
        price = Decimal(random.random() * random.randrange(1000))
        price = utils.round_decimal(price)

        order = MarketOrderFactory.build(
            side=MarketOrder.SIDE_CHOICES.buy, quantity=quantity, price=price
        )

        assert order.trade_value_estimate == fee_utils.calc_fee_estimate(
            quantity,
            price,
            MarketOrder.SIDE_CHOICES.buy,
            order.account.client.client_group_id,
        )["total_trade_value"]

    def test_trade_value_estimate_sell(self, fee_fixtures):
        quantity = random.randrange(5_000_000)
        price = Decimal(random.random() * random.randrange(1000))
        price = utils.round_decimal(price)

        order = MarketOrderFactory.build(
            side=MarketOrder.SIDE_CHOICES.sell, quantity=quantity, price=price
        )

        assert order.trade_value_estimate == fee_utils.calc_fee_estimate(
            quantity,
            price,
            MarketOrder.SIDE_CHOICES.sell,
            order.account.client.client_group_id,
        )["total_trade_value"]

    def test_generate_fix_message_generates_correct_message(self):
        with connection_manager("order_management"):
            order = MarketOrderFactory.build()
            fix_order = order.generate_fix_message(
                connection.protocol.MsgType.NewOrderSingle
            )
            fix_order[999] = "abc"

            assert fix_order.Account == order.account_id
            assert fix_order.Symbol == order.security.symbol
            assert fix_order.TransactTime is not None
            assert fix_order.ExpireDate == (
                timezone.now() + timedelta(days=1)
            ).date().strftime(
                "%Y%m%d"
            )  # YYYYMMDD
            assert fix_order.ExDestination == order.security.ex_destination
            assert fix_order.SecurityType == order.security.security_type
            assert fix_order[999] == "abc"
            assert fix_order.OrderFlags == 1024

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

    def test_status_display_django_2_2_regression_236(self):
        # https://github.com/pallidus-fintech/sharekiosk_backend/issues/236
        order = MarketOrderFactory.build(status=MarketOrder.STATUS_CHOICES.booked)

        assert (
            order.get_status_display()
            == MarketOrder.STATUS_CHOICES[MarketOrder.STATUS_CHOICES.booked]
        )

    @pytest.mark.django_db(transaction=True)
    def test_clean_no_holdings_fails_validation(self, fee_fixtures):
        try:
            client_company = CompanyClientFactory.create(registry_sync_active=True)
            security = SecurityFactory.create()

            order = MarketOrderFactory.create(
                account=client_company.account,
                security=security,
                side=MarketOrder.SIDE_CHOICES.sell,
                quantity=50,
                transact_time=timezone.now(),
            )

            order.clean()

            pytest.fail("Did not raise exception!")
        except ValidationError as e:
            assert "No 'None' shares available to sell" in e.messages[0]

    @pytest.mark.django_db
    def test_clean_sell_checks_available_quantity(self, fee_fixtures):
        now = timezone.now()
        account = AccountFactory.create()
        security = SecurityFactory.create()

        position = PositionFactory.create(
            account=account,
            symbol=security.symbol,
            balance=Decimal(100),
            available=Decimal(100),
            locked=Decimal(0),
            last_update_time=now - timedelta(days=2),
        )

        MarketOrderFactory.create(  # Next synced order
            account=account,
            security=security,
            side=MarketOrder.SIDE_CHOICES.sell,
            quantity=Decimal(10),
            status=MarketOrder.STATUS_CHOICES.new,
            transact_time=now - timedelta(days=1),
            created=now - timedelta(days=1),
            start_date=now - timedelta(days=1),
        )

        position.locked = Decimal(10)
        position.available = Decimal(90)
        position.last_update_time = now
        position.save()  # Simulate 'get_positions'.

        un_synced_order = MarketOrderFactory.build(
            account=account,
            security=security,
            side=MarketOrder.SIDE_CHOICES.sell,
            quantity=Decimal(90),
            transact_time=now + timedelta(days=1),
            created=now + timedelta(days=1),
            start_date=None,
        )

        un_synced_order.clean()  # Test no exception

        un_synced_order.quantity = Decimal(91)

        try:
            un_synced_order.clean()
            assert False  # Should not reach here
        except ValidationError as e:
            assert e


class TestTrustModel:
    def test_get_short_name_adds_suffix(self):
        trust = TrustFactory.build(name="ACME")
        assert trust.get_short_name().endswith("Trust")

    def test_get_full_name_adds_suffix(self):
        trust = TrustFactory.build(name="ACME")
        assert trust.get_short_name().endswith("Trust")
