from collections import OrderedDict

import pytest
from django.views import View

from atrade_backend.clients import views
from ...clients.tests.factories import IndividualClientFactory
from ...clients.forms import (
    ClientForm,
    IndividualForm,
    IndividualClientForm,
    OrganizationClientForm,
    NextOfKinForm,
)
from ...clients.models import Client
from ...clients.views import ClientView, ClientCreateView
from ...common.views import NestedFormView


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
    def test_form_class_property_by_kwargs(self):
        class ClientTest(ClientView, View):
            kwargs = {"type": "organization"}

        test_view = ClientTest()
        assert test_view.form_class == OrganizationClientForm

    def test_form_class_property_by_object(self):
        class ClientTest(ClientView, View):
            kwargs = {}
            object = IndividualClientFactory.build()

        test_view = ClientTest()
        assert test_view.form_class == IndividualClientForm


def test_remove_next_of_kin_if_empty():

    next_of_kin_data = {
        "next_of_kin-name": "",
        "next_of_kin-email": "",
        "next_of_kin-address": "",
        "next_of_kin-phone": "",
        "next_of_kin-relationship": "",
    }

    forms = {"next_of_kin": NextOfKinForm(data=next_of_kin_data)}

    assert "next_of_kin" not in views._remove_next_of_kin_form_if_empty(forms)


def test_remove_next_of_kin_if_empty_not_empty():

    next_of_kin_data = {
        "next_of_kin-name": "Jane Doe",
        "next_of_kin-email": "",
        "next_of_kin-address": "",
        "next_of_kin-phone": "",
        "next_of_kin-relationship": "",
    }

    forms = {"next_of_kin": NextOfKinForm(data=next_of_kin_data)}

    assert "next_of_kin" in views._remove_next_of_kin_form_if_empty(forms)
