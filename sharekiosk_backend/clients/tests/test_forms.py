import pytest
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ImproperlyConfigured
from datetime import datetime

from django.utils import timezone

from ...clients.tests.factories import (
    IndividualClientFactory,
    DocumentTypeFactory,
    MarketOrderFactory,
)
from ...core.api.serializers import FlatJSONSerializer
from ...clients.models import (
    Client,
    Individual,
    Contact,
    Bank,
    Company,
    JURISTIC_PERSON_INDIVIDUAL,
)

from ...clients.forms import (
    IndividualClientForm,
    DocumentForm,
    DocumentFormHelper,
    MarketOrderForm,
)
from ...core.forms import NestedModelForm, Span


class NestedContactFormMock(NestedModelForm):
    class Meta:
        model = Contact
        parent_model = Individual
        foreign_key_field = "contact"

        fields = ["first_name", "last_name"]


class NestedIndividualFormMock(NestedModelForm):
    class Meta:
        model = Individual
        parent_model = Client
        foreign_key_field = JURISTIC_PERSON_INDIVIDUAL

        nested_forms = [NestedContactFormMock]

        fields = ["identifier_type", "identifier"]


class TestNestedModelForm:
    def test_no_parent_model_or_nested_forms(self):
        with pytest.raises(ImproperlyConfigured):

            class NestedModelFormNoParentOrNestedFormsMock(NestedModelForm):
                class Meta:
                    model = Individual

                    fields = "__all__"

            NestedModelFormNoParentOrNestedFormsMock()

    def test_no_parent_model(self):
        class NestedModelFormNoParentMock(NestedModelForm):
            class Meta:
                model = Individual
                nested_forms = [NestedContactFormMock]

                fields = "__all__"

        assert NestedModelFormNoParentMock() is not None

    def test_no_nested_forms(self):
        class NestedModelFormNoNestedFormsMock(NestedModelForm):
            class Meta:
                model = Individual
                parent_model = Client
                foreign_key_field = JURISTIC_PERSON_INDIVIDUAL

                fields = "__all__"

        assert NestedModelFormNoNestedFormsMock() is not None

    def test_parent_model_without_foreign_key(self):
        with pytest.raises(ImproperlyConfigured):

            class NestedModelFormNoForeignKeyNestedFormsMock(NestedModelForm):
                class Meta:
                    model = Individual
                    parent_model = Client

                    fields = "__all__"

            NestedModelFormNoForeignKeyNestedFormsMock()

    def test_foreign_key_prefix(self):
        assert NestedIndividualFormMock().prefix == JURISTIC_PERSON_INDIVIDUAL

    def test_default_prefix(self):
        class NestedIndividualFormNoForeignKeyMock(NestedModelForm):
            class Meta:
                model = Individual

                nested_forms = [NestedContactFormMock]

                fields = "__all__"

        assert NestedIndividualFormNoForeignKeyMock().prefix == "individual"

    def test_configure_read_only(self):
        test_form = NestedIndividualFormMock()
        assert not any(
            isinstance(field.widget, Span) for field in test_form.fields.values()
        )

        test_form = NestedIndividualFormMock(read_only=True)
        assert all(
            isinstance(field.widget, Span) for field in test_form.fields.values()
        )

    def test_get_nested_forms_no_instances(self, individual_client_form_data):
        form_data = FlatJSONSerializer.flatten_json_data(
            individual_client_form_data, root_prefix="client"
        )

        form_kwargs = {"data": form_data}

        test_form = NestedIndividualFormMock(**form_kwargs)
        forms = test_form.get_nested_forms(**form_kwargs)

        assert len(forms) == 2
        assert all(form.is_valid() for form in forms.values())

        individual = forms[JURISTIC_PERSON_INDIVIDUAL].instance
        assert individual.identifier_type.type == "Identity document"
        assert individual.identifier == "7703175014085"

        contact = forms["contact"].instance
        assert contact.first_name == "John"
        assert contact.last_name == "Doe"

    def test_get_nested_forms_edit_instances(
        self, individual_client_form_data, bank_fixtures
    ):

        form_data = FlatJSONSerializer.flatten_json_data(
            individual_client_form_data, root_prefix="client"
        )

        bank_name = form_data.pop("bank_name-name")
        test_bank = Bank.objects.get(name=bank_name)
        # test_bank.save()
        # Simulate selecting bank name from dropdown
        form_data["bank_account-bank_name"] = test_bank.id

        form_kwargs = {"data": form_data}

        test_form = IndividualClientForm(**form_kwargs)
        forms = test_form.get_nested_forms(**form_kwargs)

        test_client = NestedModelForm.save_forms(forms)
        assert test_client.juristic_person_individual.contact.first_name == "John"

        form_kwargs["instance"] = test_client
        form_data["contact-first_name"] = "Jane"
        forms = test_form.get_nested_forms(**form_kwargs)

        assert all(form.is_valid() for form in forms.values())

        test_client = NestedModelForm.save_forms(forms)
        assert test_client.juristic_person_individual.contact.first_name == "Jane"


class TestClientForm:
    def test_system_assigned_fields_are_disabled(self, individual_client_form_data):

        form_data = FlatJSONSerializer.flatten_json_data(
            individual_client_form_data, root_prefix="client"
        )

        form_data["client-start"] = "2018-01-01"
        form_kwargs = {"data": form_data}

        test_form = IndividualClientForm(**form_kwargs)
        test_form.is_valid()

        assert test_form.fields["client_id"].disabled is True
        assert test_form.fields["account_id"].disabled is True

    def test_clean_start_no_instance_uses_provided_data(
        self, individual_client_form_data
    ):

        form_data = FlatJSONSerializer.flatten_json_data(
            individual_client_form_data, root_prefix="client"
        )

        form_data["client-start"] = "2018-01-01"
        form_kwargs = {"data": form_data}

        test_form = IndividualClientForm(**form_kwargs)
        test_form.is_valid()

        assert datetime.strptime(
            str(test_form.clean_start()), "%Y-%m-%d"
        ) == datetime.strptime("2018-01-01", "%Y-%m-%d")

    def test_clean_start_instance_forces_read_only(self, individual_client_form_data):

        form_data = FlatJSONSerializer.flatten_json_data(
            individual_client_form_data, root_prefix="client"
        )

        form_kwargs = {"data": form_data, "instance": IndividualClientFactory.create()}

        test_form = IndividualClientForm(**form_kwargs)
        test_form.is_valid()

        assert test_form.clean_start() == timezone.now().date()


class TestDocumentForm:
    def test_type_limited_document_form_factory_all_client_types(self):

        client = IndividualClientFactory.create()
        all_types = DocumentTypeFactory.create(
            type="ID document", juristic_person_type="", required=False
        )
        all_types.juristic_person_type.set([])

        form = DocumentForm.type_limited_document_form_factory(client)()
        choices = list(form.fields["type"].choices)

        assert len(choices) == 2
        assert choices[-1][1] == all_types.type

    def test_type_limited_document_form_factory_this_client_type_only(self):

        client = IndividualClientFactory.create()
        individual_type = ContentType.objects.get_for_model(Individual)
        company_type = ContentType.objects.get_for_model(Company)

        all_types = DocumentTypeFactory.create(
            type="ID document", juristic_person_type="", required=False
        )
        all_types.juristic_person_type.set([])

        this_type = DocumentTypeFactory.create(
            type="Address", juristic_person_type="", required=False
        )
        this_type.juristic_person_type.set([individual_type])

        another_type = DocumentTypeFactory.create(
            type="Tax doc", juristic_person_type="", required=False
        )
        another_type.juristic_person_type.set([company_type])

        form = DocumentForm.type_limited_document_form_factory(client.juristic_person)()
        choices = list(form.fields["type"].choices)

        assert len(choices) == 3
        assert choices[-1][1].startswith(all_types.type)
        assert choices[-2][1].startswith(this_type.type)


class TestDocumentFormHelper:
    def test_form_helper_disables_fields_in_read_only_mode(self):

        helper = DocumentFormHelper(read_only=True)
        assert all(
            "disabled" in field.attrs for field in helper.layout.fields[0].fields
        )


class TestMarketOrderForm:
    def test_clean_quantity_with_decimals_fails_validation(self, fee_fixtures):
        order = MarketOrderFactory.create()

        test_form = MarketOrderForm(
            data={
                "account": order.account_id,
                "security": order.security_id,
                "side": order.side,
                "quantity": 12.34,
                "price": order.price,
                "time_in_force": order.time_in_force,
            }
        )

        assert test_form.is_valid() is False
        assert (
            test_form.errors["quantity"][0]
            == "Quantity must be a whole number and cannot contain any decimals."
        )

    def test_clean_price_with_more_than_two_decimals_fails_validation(
        self, fee_fixtures
    ):
        order = MarketOrderFactory.create()

        test_form = MarketOrderForm(
            data={
                "account": order.account_id,
                "security": order.security_id,
                "side": order.side,
                "quantity": order.quantity,
                "price": 12.3456,
                "time_in_force": order.time_in_force,
            }
        )

        assert test_form.is_valid() is False
        assert (
            test_form.errors["price"][0]
            == "Ensure that there are no more than 2 decimal places."
        )
