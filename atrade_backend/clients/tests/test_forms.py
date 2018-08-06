import pytest
from django.core.exceptions import ImproperlyConfigured
from django.test import TestCase

from ...clients.models import Address, Client, Individual

from ...clients.forms import NestedModelForm


class NestedAddressFormMock(NestedModelForm):
    class Meta:
        model = Address
        parent_model = Individual

        fields = "__all__"


class NestedIndividualFormMock(NestedModelForm):
    class Meta:
        model = Individual
        parent_model = Client
        foreign_key_field = "juristic_person_individual"

        nested_forms = [NestedAddressFormMock]

        fields = "__all__"


class TestNestedModelForm(TestCase):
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
                nested_forms = [NestedAddressFormMock]

                fields = "__all__"

        self.assertIsNotNone(NestedModelFormNoParentMock())

    def test_no_nested_forms(self):
        class NestedModelFormNoNestedFormsMock(NestedModelForm):
            class Meta:
                model = Individual
                parent_model = Client

                fields = "__all__"

        self.assertIsNotNone(NestedModelFormNoNestedFormsMock())

    def test_foreign_key_prefix(self):
        self.assertEquals(
            NestedIndividualFormMock().prefix, "juristic_person_individual"
        )

    def test_default_prefix(self):
        class NestedIndividualFormNoForeignKeyMock(NestedModelForm):
            class Meta:
                model = Individual
                parent_model = Client

                nested_forms = [NestedAddressFormMock]

                fields = "__all__"

        self.assertEquals(NestedIndividualFormNoForeignKeyMock().prefix.lower(), "individual")
