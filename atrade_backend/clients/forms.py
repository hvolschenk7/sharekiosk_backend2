from django import forms
from crispy_forms.helper import FormHelper
from django.core.exceptions import ImproperlyConfigured
from django.forms.utils import ErrorList

from .models import (
    Client,
    Contact,
    Individual,
    Organization,
    BankAccount,
    Address,
    NextOfKin,
    JuristicPersonModel,
)
from ..users.models import User


class Span(forms.Widget):
    template_name = "forms/widgets/span.html"


class NestedModelForm(forms.ModelForm):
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

        if (
            getattr(self.Meta, "parent_model", None) is None
            and getattr(self.Meta, "nested_forms", None) is None
        ):
            raise ImproperlyConfigured(
                "Creating a NestedModelForm without either the 'parent_form' or 'nested_forms'"
                "attributes is prohibited;"
            )

        # Automatically set the prefix
        if prefix is None:
            prefix = getattr(self.Meta, "foreign_key_field", self.Meta.model.__name__)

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

        widgets = {"date_of_birth": forms.TextInput(attrs={"type": "date"})}

        parent_model = Client
        foreign_key_field = "juristic_person_individual"
        nested_forms = [BankAccountForm, AddressForm, ContactForm]


class OrganizationForm(NestedModelForm):
    class Meta:
        model = Organization
        fields = ["registration_number", "company_name", "company_tax_year_end"]

        widgets = {"company_tax_year_end": forms.TextInput(attrs={"type": "date"})}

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
