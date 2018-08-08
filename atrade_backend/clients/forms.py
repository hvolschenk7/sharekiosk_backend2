from collections import OrderedDict

import django
from crispy_forms.helper import FormHelper
from django.core.exceptions import ImproperlyConfigured
from django.forms.utils import ErrorList

from atrade_backend.clients.utils import rgetattr
from .models import (
    Client,
    Contact,
    Individual,
    Organization,
    BankAccount,
    Address,
    NextOfKin,
    JuristicPersonModel,
    Bank,
)
from ..users.models import User


class Span(django.forms.Widget):
    template_name = "forms/widgets/span.html"


class NestedModelForm(django.forms.ModelForm):
    def __init__(
        self,
        data=None,
        files=None,
        auto_id="id_%s",
        prefix=None,
        initial=None,
        error_class=ErrorList,
        label_suffix=None,
        empty_permitted=False,
        instance=None,
        parent_instance=None,
        use_required_attribute=None,
        read_only=False,
    ):

        parent_model = getattr(self.Meta, "parent_model", None)
        if parent_model is None and getattr(self.Meta, "nested_forms", None) is None:
            raise ImproperlyConfigured(
                "Creating a NestedModelForm without either the 'parent_form' or 'nested_forms'"
                " attributes is prohibited;"
            )

        if (
            parent_model is not None
            and getattr(self.Meta, "foreign_key_field", None) is None
        ):
            raise ImproperlyConfigured(
                "Creating a NestedModelForm with a 'parent_model' without providing a 'foreign_key_field'"
                " attributes is prohibited;"
            )

        # Automatically set the prefix
        if prefix is None:
            prefix = getattr(
                self.Meta, "foreign_key_field", self.Meta.model.__name__.lower()
            )

        super(NestedModelForm, self).__init__(
            data=data,
            files=files,
            auto_id=auto_id,
            prefix=prefix,
            initial=initial,
            error_class=error_class,
            label_suffix=label_suffix,
            empty_permitted=empty_permitted,
            instance=instance,
            use_required_attribute=use_required_attribute,
        )

        self.parent_instance = parent_instance
        self.helper = FormHelper()
        self.configure_form(read_only=read_only)

    def configure_form(self, read_only=False):
        # Don't display <form> tag for each individual form
        self.helper.form_tag = False
        if read_only:
            for field in self.fields.values():
                field.widget = Span()

        return self

    def get_nested_forms(self, **form_kwargs):
        # Get nested forms
        forms = OrderedDict({self.prefix: self})

        parent_instance = form_kwargs.get("instance", None)
        for nested_form_class in self.Meta.nested_forms:
            nested_instance = parent_instance

            if parent_instance is not None:
                nested_instance = rgetattr(
                    parent_instance, nested_form_class.Meta.foreign_key_field
                )

                try:
                    if nested_instance is not None:
                        # Check to ensure that the nested instance is itself a model instance
                        getattr(nested_instance, "pk")
                    elif form_kwargs.get("read_only", False):
                        # Don't need to show empty forms in display mode
                        continue
                except AttributeError:
                    # No attributes: must be a queryset - get object
                    # TODO: validate assumption that there will always be a 1:1 relationship
                    # between "instance" and "nested_instance"?
                    nested_instance = nested_instance.get()

            form_kwargs["parent_instance"] = parent_instance
            form_kwargs["instance"] = nested_instance
            nested_form = nested_form_class(**form_kwargs)

            forms[nested_form.Meta.foreign_key_field] = nested_form
            if getattr(nested_form.Meta, "nested_forms", None):
                forms = OrderedDict(
                    {**forms, **nested_form.get_nested_forms(**form_kwargs)}
                )

        return forms

    @classmethod
    def save_forms(cls, forms):

        foreign_instances = {}
        last_object = None

        def update_foreignkey_fields(form):
            for foreign_class, foreign_key_relationships in foreign_instances.items():
                if isinstance(form.instance, foreign_class):

                    for attr, instance in foreign_key_relationships.items():
                        setattr(form.instance, attr, instance)

        def store_foreign_instances(form):
            if hasattr(form.Meta, "parent_model"):
                foreign_key_relationships = foreign_instances.get(
                    form.Meta.parent_model, {}
                )
                foreign_key_relationships[form.Meta.foreign_key_field] = last_object

                foreign_instances[form.Meta.parent_model] = foreign_key_relationships

        # Create instances in reverse order, resolving foreign fields as necessary
        for form in reversed(forms.values()):
            update_foreignkey_fields(form)
            last_object = form.save()

            store_foreign_instances(form)

        return last_object


class UserForm(NestedModelForm):
    class Meta:
        model = User
        fields = [
            "username",
            "email",
            "security_question",
            "security_answer",
            "force_password_reset",
        ]

        parent_model = Client
        foreign_key_field = "user"


class BankAccountForm(NestedModelForm):
    class Meta:
        model = BankAccount
        fields = [
            "bank_name",
            "account_holder",
            "account_number",
            "branch",
            "branch_code",
        ]

        bank_name = django.forms.ModelChoiceField(Bank.objects.all())

        parent_model = JuristicPersonModel
        foreign_key_field = "bank_account"


class AddressForm(NestedModelForm):
    class Meta:
        model = Address
        fields = ["line_1", "line_2", "city", "province", "post_code"]

        parent_model = JuristicPersonModel
        foreign_key_field = "address"


class NextOfKinForm(NestedModelForm):
    class Meta:
        model = NextOfKin
        fields = ["name", "phone", "email", "address", "relationship"]

        parent_model = Contact
        foreign_key_field = "next_of_kin"


class ContactForm(NestedModelForm):
    class Meta:
        model = Contact
        fields = [
            "first_name",
            "middle_name",
            "last_name",
            "cell_phone",
            "home_phone",
            "work_phone",
            "email_address",
        ]

        parent_model = JuristicPersonModel
        foreign_key_field = "contact"

        nested_forms = [NextOfKinForm]


class JuristicPersonFormMixin:
    class Meta:
        fields = [
            "tax_number",
            "country_of_domicile",
            "resident_status",
            "fica_compliant",
        ]

        abstract = True


class IndividualForm(JuristicPersonFormMixin, NestedModelForm):
    class Meta:
        model = Individual
        fields = [
            "identifier",
            "identifier_type",
            "date_of_birth",
            "nationality",
            # JuristicPersonMixin
            "tax_number",
            "country_of_domicile",
            "resident_status",
            "fica_compliant",
        ]

        widgets = {"date_of_birth": django.forms.TextInput(attrs={"type": "date"})}

        parent_model = Client
        foreign_key_field = "juristic_person_individual"
        nested_forms = [BankAccountForm, AddressForm, ContactForm]


class OrganizationForm(NestedModelForm):
    class Meta:
        model = Organization
        fields = ["registration_number", "company_name", "company_tax_year_end"]

        widgets = {
            "company_tax_year_end": django.forms.TextInput(attrs={"type": "date"})
        }

        parent_model = Client
        foreign_key_field = "juristic_person_organization"
        nested_forms = [BankAccountForm, AddressForm, ContactForm]


class ClientForm(NestedModelForm):
    class Meta:
        model = Client
        fields = [
            # "user",
            "zanibal_id",
            "zanibal_client_number",
            "client_group",
            # "juristic_person_individual",
            # "juristic_person_organization",
            "terms_accepted",
        ]

        abstract = True


class IndividualClientForm(ClientForm):
    class Meta(ClientForm.Meta):

        nested_forms = [UserForm, IndividualForm]


class OrganizationClientForm(ClientForm):
    class Meta(ClientForm.Meta):

        nested_forms = [UserForm, OrganizationForm]
