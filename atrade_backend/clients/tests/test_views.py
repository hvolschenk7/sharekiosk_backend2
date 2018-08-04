from collections import OrderedDict

import pytest
from django.test import TestCase
from django.core.exceptions import ImproperlyConfigured

from ...clients.forms import ClientForm, IndividualForm
from ...clients.models import Client
from ...clients.views import MultiFormView, BaseMultiFormCreateView


class TestMultiFormView(TestCase):
    def setUp(self):
        class TestView(MultiFormView):
            model = Client
            form_classes = OrderedDict(
                {"individual": (IndividualForm, ""), "client": (ClientForm, "")}
            )

        self.view = TestView()

    def test_initialization_no_form_classes(self):
        with pytest.raises(ImproperlyConfigured):

            class TestView(MultiFormView):
                form_classes = {}

            TestView()

    def test_initialization_wrong_model(self):
        with pytest.raises(ImproperlyConfigured):

            class TestView(MultiFormView):
                form_classes = OrderedDict(
                    {"client": (ClientForm, ""), "individual": (IndividualForm, "")}
                )

            TestView()

    def test_root_form(self):
        self.assertEqual(self.view.root_form, self.view.form_classes["client"][0])

    def test_success_message(self):
        self.assertEqual(self.view.success_message, "Client saved!")

    def test_error_message(self):
        self.assertEqual(
            self.view.error_message,
            "Error saving Client - please review validation errors for details.",
        )

    def test_create_messages(self):
        class TestView(BaseMultiFormCreateView):
            model = Client
            form_classes = OrderedDict(
                {"individual": (IndividualForm, ""), "client": (ClientForm, "")}
            )

        view = TestView()
        self.assertEqual(view.success_message, "Client created!")
        self.assertEqual(
            view.error_message,
            "Error creating new Client - please review validation errors for details.",
        )
