import functools

from django import forms
from crispy_forms.helper import FormHelper

from .models import (
    Client,
    Contact,
    Individual,
    Organization,
    BankAccount,
    Address,
    NextOfKin,
)
from ..users.models import User


def rgetattr(obj, attr, *args):
    def _getattr(obj, attr):
        return getattr(obj, attr, *args)

    return functools.reduce(_getattr, [obj] + attr.split("."))


def config_form(key, form, read_only=False):
    form.prefix = key
    form.helper = FormHelper()

    # Don't display <form> tag for each individual form
    form.helper.form_tag = False
    if read_only:
        for field in form.fields.values():
            field.widget = Span()

    return form


def get_forms(form_classes, read_only=False, **kwargs):
    """
       Starting at the root instance, try to:
            1. get the attribute defined in 'form_classes'
            2. instantiate a new form for each object with a foreign key relationship
    """
    configured_forms = {}
    root_instance = kwargs["instance"]

    for key, form_details in form_classes.items():
        child_instance = root_instance
        if child_instance is not None:
            if len(form_details[1]) > 0:
                child_instance = rgetattr(root_instance, form_details[1])

            try:
                # Check to ensure that the child is itself a model instance
                getattr(child_instance, "pk")
            except AttributeError:
                # No attributes: must be a queryset - get object
                # TODO: validate assumption that there will always be a 1:1 relationship
                # between "instance" and "child_instance"?
                child_instance = child_instance.get()

        # Temporarily change kwargs 'instance' so that we can use the standard
        # constructor for creating the form
        kwargs["instance"] = child_instance
        form = form_details[0](**kwargs)
        configured_forms[key] = config_form(key, form, read_only=read_only)

    # Reset kwargs 'instance' to the original root instance.
    kwargs["instance"] = root_instance
    return configured_forms


class Span(forms.Widget):
    template_name = "forms/widgets/span.html"


class UserForm(forms.ModelForm):
    class Meta:
        model = User
        fields = [
            "username",
            "email",
            "security_question",
            "security_answer",
            "force_password_reset",
        ]


class BankAccountForm(forms.ModelForm):
    class Meta:
        model = BankAccount
        fields = [
            "bank_name",
            "account_holder",
            "account_number",
            "branch",
            "branch_code",
        ]


class AddressForm(forms.ModelForm):
    class Meta:
        model = Address
        fields = ["line_1", "line_2", "city", "province", "post_code"]


class ContactForm(forms.ModelForm):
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


class NextOfKinForm(forms.ModelForm):
    class Meta:
        model = NextOfKin
        fields = ["name", "phone", "email", "address", "relationship"]


class JuristicPersonFormMixin:
    class Meta:
        fields = [
            "tax_number",
            "country_of_domicile",
            "resident_status",
            "fica_compliant",
        ]

        abstract = True


class IndividualForm(JuristicPersonFormMixin, forms.ModelForm):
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


class OrganizationForm(forms.ModelForm):
    class Meta:
        model = Organization
        fields = ["registration_number", "company_name", "company_tax_year_end"]

        widgets = {"company_tax_year_end": forms.TextInput(attrs={"type": "date"})}


class ClientForm(forms.ModelForm):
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
