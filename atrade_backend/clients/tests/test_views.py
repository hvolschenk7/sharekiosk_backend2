from collections import OrderedDict

import pytest
from django.views import View

from atrade_backend.clients import views
from ...clients.tests.factories import ClientFactory
from ...clients.forms import (
    ClientForm,
    IndividualForm,
    IndividualClientForm,
    OrganizationClientForm,
    NextOfKinForm,
)
from ...clients.models import Client
from ...clients.views import ClientViewMixin
from ...common.views import NestedFormView, BaseNestedFormCreateView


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
        class TestView(BaseNestedFormCreateView):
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


class TestClientViewMixin:
    def test_form_class_property_by_kwargs(self):
        class MixinTest(ClientViewMixin, View):
            kwargs = {"type": "organization"}

        test_view = MixinTest()
        assert test_view.form_class == OrganizationClientForm

    def test_form_class_property_by_object(self):
        class MixinTest(ClientViewMixin, View):
            kwargs = {}
            object = ClientFactory.build()

        test_view = MixinTest()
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
