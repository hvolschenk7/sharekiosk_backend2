import django
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, Fieldset, Field
from django.db.models import Q
from django.forms import ModelForm
from django.forms.utils import ErrorList

from atrade_backend.common.forms import NestedModelForm
from .models import (
    Client,
    Contact,
    Individual,
    Company,
    BankAccount,
    ResidentialAddress,
    PostalAddress,
    AlternateContact,
    JuristicPersonModel,
    Bank,
    Document,
    Trust,
    DocumentType,
)
from ..users.models import User


class UserForm(NestedModelForm):
    class Meta:
        model = User
        fields = [
            "username",
            "email",
            "security_question",
            "security_answer",
            "is_active",
            "force_password_reset",
        ]

        parent_model = Client
        foreign_key_field = "user"


class BankAccountForm(NestedModelForm):
    class Meta:
        model = BankAccount
        fields = [
            "account_holder",
            "account_number",
            "bank_name",
            "branch",
            "branch_code",
        ]

        bank_name = django.forms.ModelChoiceField(Bank.objects.all())

        parent_model = JuristicPersonModel
        foreign_key_field = "bank_account"


class ResidentialAddressForm(NestedModelForm):
    class Meta:
        model = ResidentialAddress
        fields = ["line_1", "line_2", "city", "province", "post_code"]

        parent_model = JuristicPersonModel
        foreign_key_field = "residential_address"


class PostalAddressForm(NestedModelForm):
    class Meta:
        model = PostalAddress
        fields = ["line_1", "line_2", "city", "province", "post_code"]

        parent_model = JuristicPersonModel
        foreign_key_field = "postal_address"


class AlternateContactForm(NestedModelForm):
    class Meta:
        model = AlternateContact
        fields = ["name", "phone", "email", "address", "relationship"]

        parent_model = Contact
        foreign_key_field = "alternate_contact"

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

        super().__init__(
            data=data,
            files=files,
            auto_id=auto_id,
            prefix=prefix,
            initial=initial,
            error_class=error_class,
            label_suffix=label_suffix,
            empty_permitted=empty_permitted,
            instance=instance,
            parent_instance=parent_instance,
            use_required_attribute=use_required_attribute,
            read_only=read_only,
        )

        # Override model field to allow saving form without having to supply values.
        # Allows alternate contact to be deleted by simply saving an empty form.
        self.fields["name"].required = False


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

        nested_forms = [AlternateContactForm]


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
            "identifier_type",
            "identifier",
            "date_of_birth",
            "date_of_death",
            "date_of_insolvency",
            "nationality",
            # JuristicPersonMixin
            "country_of_domicile",
            "resident_status",
            "tax_number",
            "fica_compliant",
        ]

        widgets = {
            "date_of_birth": django.forms.TextInput(attrs={"type": "date"}),
            "date_of_death": django.forms.TextInput(attrs={"type": "date"}),
            "date_of_insolvency": django.forms.TextInput(attrs={"type": "date"}),
        }

        parent_model = Client
        foreign_key_field = "juristic_person_individual"
        nested_forms = [
            BankAccountForm,
            ResidentialAddressForm,
            PostalAddressForm,
            ContactForm,
        ]


class CompanyForm(JuristicPersonFormMixin, NestedModelForm):
    class Meta:
        model = Company
        fields = [
            "name",
            "registration_number",
            "country_of_domicile",
            "resident_status",
            # JuristicPersonMixin
            "tax_number",
            "tax_year_end",
            "fica_compliant",
        ]

        parent_model = Client
        foreign_key_field = "juristic_person_company"
        nested_forms = [
            BankAccountForm,
            ResidentialAddressForm,
            PostalAddressForm,
            ContactForm,
        ]


class TrustForm(JuristicPersonFormMixin, NestedModelForm):
    class Meta:
        model = Trust
        fields = [
            "name",
            "trust_number",
            "country_of_domicile",
            "resident_status",
            "tax_number",
            "tax_year_end",
            # JuristicPersonMixin
            "fica_compliant",
        ]

        parent_model = Client
        foreign_key_field = "juristic_person_trust"
        nested_forms = [
            BankAccountForm,
            ResidentialAddressForm,
            PostalAddressForm,
            ContactForm,
        ]


class ClientForm(NestedModelForm):
    class Meta:
        model = Client
        fields = [
            # "user",
            "client_group",
            "channel",
            "start",
            "end",
            "zanibal_id",
            "zanibal_client_number",
            "broker_account_id",
            "clearing_house_id",
            "dwt_exemption_code",
            "dwt_percentage",
            # "juristic_person_individual",
            # "juristic_person_company",
            "terms_accepted",
        ]

        abstract = True

        widgets = {
            "start": django.forms.TextInput(
                attrs={"type": "date", "readonly": "readonly"}
            ),
            "end": django.forms.TextInput(attrs={"type": "date"}),
        }

    def clean_start(self):
        instance = getattr(self, "instance", None)
        if instance and instance.id:
            return instance.start
        else:
            return self.cleaned_data["start"]


class IndividualClientForm(ClientForm):
    class Meta(ClientForm.Meta):

        nested_forms = [UserForm, IndividualForm]


class CompanyClientForm(ClientForm):
    class Meta(ClientForm.Meta):

        nested_forms = [UserForm, CompanyForm]


class TrustClientForm(ClientForm):
    class Meta(ClientForm.Meta):

        nested_forms = [UserForm, TrustForm]


class DocumentForm(ModelForm):

    BLANK_CHOICE = (("", "---------"),)

    class Meta:
        model = Document
        fields = ("type", "file", "status")

    @classmethod
    def type_limited_document_form_factory(cls, client, prefix=None):

        # Create Document form with document type choices limited to those of the current client's juristic person type
        class TypeLimitedDocumentForm(DocumentForm):
            def __init__(self, *args, **kwargs):
                if prefix is not None:
                    kwargs.update({"prefix": prefix})

                super().__init__(*args, **kwargs)
                doc_types = DocumentType.objects.get_document_types(client)
                doc_type_choices = [
                    (doc_type.id, doc_type.type) for doc_type in doc_types
                ]
                self.fields["type"].choices = self.BLANK_CHOICE + tuple(
                    doc_type_choices
                )

        return TypeLimitedDocumentForm


class DocumentFormHelper(FormHelper):
    def __init__(self, *args, **kwargs):
        read_only = kwargs.pop("read_only", False)
        super().__init__(*args, **kwargs)

        # Display inline table rows
        self.template = "clients/document_table_inline_formset.html"

        # Set 'custom-select' bootstrap class
        field_set = Fieldset(
            "Upload documents",
            Field("type", css_class="custom-select"),
            Field("file"),
            Field("status", css_class="custom-select"),
        )

        if read_only:
            for field in field_set:
                field.attrs["disabled"] = ""

        self.layout = Layout(field_set)

        self.form_id = "document-list-form"
