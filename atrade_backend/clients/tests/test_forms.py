import pytest
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ImproperlyConfigured
from datetime import date, datetime

from ...clients.tests.factories import IndividualClientFactory, DocumentTypeFactory
from ...common.api.serializers import NestingSerializerMixin
from ...clients.models import Client, Individual, Contact, Bank, Company

from ...clients.forms import IndividualClientForm, DocumentForm, DocumentFormHelper
from ...common.forms import NestedModelForm, Span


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
        foreign_key_field = "juristic_person_individual"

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

    @pytest.mark.django_db
    def test_no_parent_model(self):
        class NestedModelFormNoParentMock(NestedModelForm):
            class Meta:
                model = Individual
                nested_forms = [NestedContactFormMock]

                fields = "__all__"

        assert NestedModelFormNoParentMock() is not None

    @pytest.mark.django_db
    def test_no_nested_forms(self):
        class NestedModelFormNoNestedFormsMock(NestedModelForm):
            class Meta:
                model = Individual
                parent_model = Client
                foreign_key_field = "juristic_person_individual"

                fields = "__all__"

        assert NestedModelFormNoNestedFormsMock() is not None

    @pytest.mark.django_db
    def test_parent_model_without_foreign_key(self):
        with pytest.raises(ImproperlyConfigured):

            class NestedModelFormNoForeignKeyNestedFormsMock(NestedModelForm):
                class Meta:
                    model = Individual
                    parent_model = Client

                    fields = "__all__"

            NestedModelFormNoForeignKeyNestedFormsMock()

    @pytest.mark.django_db
    def test_foreign_key_prefix(self):
        assert NestedIndividualFormMock().prefix == "juristic_person_individual"

    @pytest.mark.django_db
    def test_default_prefix(self):
        class NestedIndividualFormNoForeignKeyMock(NestedModelForm):
            class Meta:
                model = Individual

                nested_forms = [NestedContactFormMock]

                fields = "__all__"

        assert NestedIndividualFormNoForeignKeyMock().prefix == "individual"

    @pytest.mark.django_db
    def test_configure_read_only(self):
        test_form = NestedIndividualFormMock()
        assert not any(
            isinstance(field.widget, Span) for field in test_form.fields.values()
        )

        test_form = NestedIndividualFormMock(read_only=True)
        assert all(
            isinstance(field.widget, Span) for field in test_form.fields.values()
        )

    @pytest.mark.django_db
    def test_get_nested_forms_no_instances(self, individual_client_form_data):
        form_data = NestingSerializerMixin.flatten_json_data(
            individual_client_form_data, root_prefix="client"
        )

        form_kwargs = {"data": form_data}

        test_form = NestedIndividualFormMock(**form_kwargs)
        forms = test_form.get_nested_forms(**form_kwargs)

        assert len(forms) == 2
        assert all(form.is_valid() for form in forms.values())

        individual = forms["juristic_person_individual"].instance
        assert individual.identifier_type.type == "Identity document"
        assert individual.identifier == "7703175014085"

        contact = forms["contact"].instance
        assert contact.first_name == "John"
        assert contact.last_name == "Doe"

    @pytest.mark.django_db
    def test_get_nested_forms_edit_instances(self, individual_client_form_data):

        form_data = NestingSerializerMixin.flatten_json_data(
            individual_client_form_data, root_prefix="client"
        )

        bank_name = form_data["bank_name-name"]
        test_bank = Bank(name=bank_name)
        test_bank.save()
        # Simulate selecting bank name from dropdown
        form_data["bank_account-bank_name"] = form_data.pop("bank_name-name")

        form_kwargs = {"data": form_data}

        test_form = IndividualClientForm(**form_kwargs)
        forms = test_form.get_nested_forms(**form_kwargs)

        assert all(form.is_valid() for form in forms.values())

        test_client = NestedModelForm.save_forms(forms)
        assert test_client.juristic_person_individual.contact.first_name == "John"

        form_kwargs["instance"] = test_client
        form_data["contact-first_name"] = "Jane"
        forms = test_form.get_nested_forms(**form_kwargs)

        assert all(form.is_valid() for form in forms.values())

        test_client = NestedModelForm.save_forms(forms)
        assert test_client.juristic_person_individual.contact.first_name == "Jane"


class TestClientForm:
    @pytest.mark.django_db
    def test_clean_start_no_instance_uses_provided_data(
        self, individual_client_form_data
    ):

        form_data = NestingSerializerMixin.flatten_json_data(
            individual_client_form_data, root_prefix="client"
        )

        form_data["client-start"] = "2018-01-01"
        form_kwargs = {"data": form_data}

        test_form = IndividualClientForm(**form_kwargs)
        test_form.is_valid()

        assert datetime.strptime(
            str(test_form.clean_start()), "%Y-%m-%d"
        ) == datetime.strptime("2018-01-01", "%Y-%m-%d")

    @pytest.mark.django_db
    def test_clean_start_instance_forces_read_only(self, individual_client_form_data):

        form_data = NestingSerializerMixin.flatten_json_data(
            individual_client_form_data, root_prefix="client"
        )

        form_kwargs = {"data": form_data, "instance": IndividualClientFactory.create()}

        test_form = IndividualClientForm(**form_kwargs)
        test_form.is_valid()

        assert test_form.clean_start() == date.today()


class TestDocumentForm:
    @pytest.mark.django_db
    def test_type_limited_document_form_factory_all_client_types(self):

        client = IndividualClientFactory.create()
        all_types = DocumentTypeFactory.create(type="ID document")
        all_types.juristic_person_type.set([])

        form = DocumentForm.type_limited_document_form_factory(client)()
        choices = list(form.fields["type"].choices)

        assert len(choices) == 2
        assert choices[-1][1] == all_types.type

    @pytest.mark.django_db
    def test_type_limited_document_form_factory_this_client_type_only(self):

        client = IndividualClientFactory.create()
        individual_type = ContentType.objects.get_for_model(Individual)
        company_type = ContentType.objects.get_for_model(Company)

        all_types = DocumentTypeFactory.create(type="ID document")
        all_types.juristic_person_type.set([])

        this_type = DocumentTypeFactory.create(type="Address")
        this_type.juristic_person_type.set([individual_type])

        another_type = DocumentTypeFactory.create(type="Tax doc")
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
            ("disabled" in field.attrs for field in helper.layout.fields[0].fields)
        )
