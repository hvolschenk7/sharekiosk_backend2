from collections import OrderedDict

from django.test import TestCase
from django.views import View

from ...clients.tests.factories import ClientFactory
from ...clients.forms import (
    ClientForm,
    IndividualForm,
    IndividualClientForm,
    OrganizationClientForm,
)
from ...clients.models import Client
from ...clients.views import NestedFormView, BaseNestedFormCreateView, ClientViewMixin


class TestNestedFormView(TestCase):
    def setUp(self):
        class TestView(NestedFormView):
            model = Client
            nested_form_classes = OrderedDict(
                {"individual": (IndividualForm, ""), "client": (ClientForm, "")}
            )

        self.view = TestView()

    def test_success_message(self):
        self.assertEqual(self.view.success_message, "Client saved!")

    def test_error_message(self):
        self.assertEqual(
            self.view.error_message,
            "Error saving Client - please review validation errors for details.",
        )

    def test_create_messages(self):
        class TestView(BaseNestedFormCreateView):
            model = Client
            nested_form_classes = OrderedDict(
                {"individual": (IndividualForm, ""), "client": (ClientForm, "")}
            )

        view = TestView()
        self.assertEqual(view.success_message, "Client created!")
        self.assertEqual(
            view.error_message,
            "Error creating new Client - please review validation errors for details.",
        )


class TestClientViewMixin(TestCase):
    def test_form_class_property_by_kwargs(self):
        class MixinTest(ClientViewMixin, View):
            kwargs = {"type": "organization"}

        test_view = MixinTest()
        self.assertEquals(test_view.form_class, OrganizationClientForm)

    def test_form_class_property_by_object(self):
        class MixinTest(ClientViewMixin, View):
            kwargs = {}
            object = ClientFactory.build()

        test_view = MixinTest()
        self.assertEquals(test_view.form_class, IndividualClientForm)
