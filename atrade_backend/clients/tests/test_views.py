from collections import OrderedDict

import pytest
from django.views import View

from ...clients import views
from ...clients.tests.factories import IndividualClientFactory
from ...clients.forms import (
    ClientForm,
    IndividualForm,
    IndividualClientForm,
    CompanyClientForm,
    AlternateContactForm,
)
from ...clients.models import Client, AlternateContact
from ...clients.views import (
    ClientView,
    ClientCreateView,
    ClientListView,
    ClientDetailView,
)
from ...common.views import NestedFormView


def test_get_client_type_options():
    options = views._get_client_type_options()

    assert "individual" in options
    assert options["individual"] == "Individual"

    assert "company" in options
    assert options["company"] == "Company"


def test_remove_alternate_contact_if_empty():
    alternate_contact_data = {
        "alternate_contact-name": "",
        "alternate_contact-email": "",
        "alternate_contact-address": "",
        "alternate_contact-phone": "",
        "alternate_contact-relationship": "",
    }

    forms = {"alternate_contact": AlternateContactForm(data=alternate_contact_data)}

    assert "alternate_contact" not in views._remove_alternate_contact_form_if_empty(
        forms
    )


@pytest.mark.django_db
def test_delete_alternate_contact_instance_if_empty():
    with pytest.raises(AlternateContact.DoesNotExist):
        client = IndividualClientFactory.create()
        altrnate_contact_id = client.juristic_person.contact.alternate_contact.id
        forms = {"client": IndividualClientForm(instance=client)}

        assert AlternateContact.objects.get(id=altrnate_contact_id)
        views._delete_alternate_contact_instance_if_empty(forms)
        assert AlternateContact.objects.get(id=altrnate_contact_id)


def test_remove_alternate_contact_if_empty_not_empty():
    alternate_contact_data = {
        "alternate_contact-name": "Jane Doe",
        "alternate_contact-email": "",
        "alternate_contact-address": "",
        "alternate_contact-phone": "",
        "alternate_contact-relationship": "",
    }

    forms = {"alternate_contact": AlternateContactForm(data=alternate_contact_data)}

    assert "alternate_contact" in views._remove_alternate_contact_form_if_empty(forms)


@pytest.fixture
def test_view():
    class TestView(NestedFormView):
        model = Client
        nested_form_classes = OrderedDict(
            {"individual": (IndividualForm, ""), "client": (ClientForm, "")}
        )

    return TestView()


class TestNestedFormView:
    def test_success_message(self, test_view):
        assert test_view.success_message == "Client saved!"

    def test_error_message(self, test_view):
        assert (
            test_view.error_message
            == "Error saving Client - please review validation errors for details."
        )

    def test_create_messages(self):
        class TestView(ClientCreateView):
            model = Client
            nested_form_classes = OrderedDict(
                {"individual": (IndividualForm, ""), "client": (ClientForm, "")}
            )

        view = TestView()

        assert view.success_message == "Client created!"
        assert (
            view.error_message
            == "Error creating new Client - please review validation errors for details."
        )


class TestClientView:
    def test_client_type_property_by_kwargs(self):
        class ClientTest(ClientView, View):
            kwargs = {"type": "company"}

        test_view = ClientTest()
        assert test_view.client_type == "company"

    # @pytest.mark.django_db
    # def test_client_type_property_by_kwargs2(self, rf):
    #     request = rf.get("/clients/create/individual/")
    #     test_view = ClientView()
    #     response = test_view.get(request)
    #     pass

    @pytest.mark.django_db
    def test_client_type_property_by_object(self, proto_client_individual):
        class ClientTest(ClientView, View):
            kwargs = {}
            object = proto_client_individual

        test_view = ClientTest()
        assert test_view.client_type == "individual"

    def test_form_class_property_by_kwargs(self):
        class ClientTest(ClientView, View):
            kwargs = {"type": "company"}

        test_view = ClientTest()
        assert test_view.form_class == CompanyClientForm

        test_view.kwargs["type"] = "individual"
        assert test_view.form_class == IndividualClientForm

    @pytest.mark.django_db
    def test_form_class_property_by_object(
        self, proto_client_individual, proto_client_company
    ):
        class ClientTest(ClientView, View):
            kwargs = {}
            object = proto_client_individual

        test_view = ClientTest()
        assert test_view.form_class == IndividualClientForm

        test_view.object = proto_client_company
        assert test_view.form_class == CompanyClientForm

    @pytest.mark.django_db
    def test_get_context_data(self, rf):
        class ClientTest(ClientView, View):
            kwargs = {"type": "individual"}
            object = None

        test_view = ClientTest()
        request = rf.get("/clients/create/individual/")
        test_view.request = request

        context = test_view.get_context_data()
        assert "client_type" in context
        assert context["client_type"] == "individual"

    def test_get_form_kwargs(self, rf):
        class ClientTest(ClientView, View):
            pass

        data = {
            "postal-checkbox": "on",
            "residential_address-value_1": "test_value_1",
            "residential_address-value_2": "test_value_2",
        }

        test_view = ClientTest()
        request = rf.post("/clients/create/individual/", data=data)
        test_view.request = request

        kwargs = test_view.get_form_kwargs()
        assert kwargs["data"]["postal_address-value_1"] == "test_value_1"
        assert kwargs["data"]["postal_address-value_2"] == "test_value_2"


class TestClientDetailView:
    @pytest.mark.skip(reason="Need to figure out how to test views")
    @pytest.mark.django_db
    def test_get(self, rf, client, django_user_model):
        proto_client_individual = IndividualClientFactory.create()
        django_user_model.objects.create_user(
            username="test_user", password="test_password"
        )
        # proto_client_individual.user = user

        client.login(username="test_user", password="test_password")

        test_view = ClientDetailView()
        test_view.kwargs = {}
        #     "object": proto_client_individual,
        #     "uuid": proto_client_individual.uuid
        # }
        request = rf.get(f"/clients/{proto_client_individual.uuid}/")
        test_view.request = request
        response = test_view.get(request)

        print(response)

        # assert "client_types" in test_view. et_context_data()


class TestClientListView:
    @pytest.mark.django_db
    def test_get_context_data(self, rf):
        test_view = ClientListView()
        test_view.object_list = []
        request = rf.get("/clients/")
        test_view.request = request

        assert "client_types" in test_view.get_context_data()
