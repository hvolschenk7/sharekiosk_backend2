import django
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, Fieldset, Field, Div
from dal import autocomplete
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.validators import EMPTY_VALUES
from django.db.models import Q
from django.forms import (
    Form,
    ModelForm,
    ModelChoiceField,
    ChoiceField,
    DateTimeField,
    CharField,
    ClearableFileInput,
    ModelMultipleChoiceField,
    BooleanField
)
from django.forms.utils import ErrorList
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django_currentuser.middleware import get_current_authenticated_user

from sharekiosk_backend.market.models import Security, SecurityTradingStatus
from sharekiosk_backend.users.models import AccessGroup
from ..core.forms import NestedModelForm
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
    JURISTIC_PERSON_INDIVIDUAL,
    JURISTIC_PERSON_COMPANY,
    JURISTIC_PERSON_TRUST,
    CashInstruction,
    MarketOrder,
    ClientAccessGroup,
    CashWithdrawalInstructionInfo,
    # Referral,
)


class ClientAutoCompleteForm(Form):
    """
    django-autocomplete-light form that does auto-completion based on a Client's account_id or name.
    """

    query_string = ModelChoiceField(
        queryset=Client.objects.none(),
        widget=autocomplete.ModelSelect2(
            attrs={"data-placeholder": _("Client name or account ID")}
        ),
        required=False,
    )

    def __init__(self, *args, **kwargs):
        """
        Wait until the form is being constructed before setting the widget URL.

        Avoids referential import issues on 'reverse' method call.
        :param args: The standard form arguments.
        :param kwargs: The standard form keyword arguments.
        """
        super().__init__(*args, **kwargs)
        self.fields["query_string"].widget.url = reverse("clients:autocomplete")


class UserForm(NestedModelForm):
    class Meta:
        model = get_user_model()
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

        widgets = {"security_question": autocomplete.ListSelect2()}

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
        if instance is None and initial in EMPTY_VALUES:
            initial = {"force_password_reset": True}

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

        current_user = get_current_authenticated_user()
        self.fields["is_active"].disabled = current_user and not current_user.has_perm(
            "clients.approve_client"
        )

    def clean_username(self):
        return self.cleaned_data["username"].lower()  # Always convert to lowercase


class BankAccountForm(NestedModelForm):
    class Meta:
        model = BankAccount
        fields = [
            "account_holder",
            "account_number",
            "bank_name",
            "branch",
            "branch_code",
            "re_verify"
        ]

        bank_name = django.forms.ModelChoiceField(Bank.objects.all())

        parent_model = JuristicPersonModel
        foreign_key_field = "bank_account"

        widgets = {"bank_name": autocomplete.ListSelect2()}

    def _check_if_bank_verification_enabled(self):
        from sharekiosk_backend.paysoft.models import BankAccountVerificationIntegration

        verification_integration_enabled = BankAccountVerificationIntegration.objects.first()
        if verification_integration_enabled and verification_integration_enabled.enabled:
            return True
        return False

    def _check_if_branch_code_empty_and_bank_name_other(self, branch, bank_name):
        if branch in EMPTY_VALUES and bank_name.__str__() == "Other":
            return True
        return False

    def clean(self):
        cleaned_data = super().clean()
        verify = cleaned_data.get("re_verify", False)
        branch = cleaned_data.get("branch_code", None)
        bank_name = cleaned_data.get("bank_name", None)

        if verify and self._check_if_branch_code_empty_and_bank_name_other(branch, bank_name):
            self.add_error("branch_code", _("Branch code for this bank name cannot be empty"))

        if verify and not self._check_if_bank_verification_enabled():
            self.add_error("re_verify", _("Bank account verification not currently enabled"))

        return cleaned_data


class ResidentialAddressForm(NestedModelForm):
    class Meta:
        model = ResidentialAddress
        fields = ["line_1", "line_2", "city", "province", "post_code", "country"]

        parent_model = JuristicPersonModel
        foreign_key_field = "residential_address"

        widgets = {
            "province": autocomplete.ListSelect2(),
            "country": autocomplete.ListSelect2(),
        }


class PostalAddressForm(NestedModelForm):
    class Meta:
        model = PostalAddress
        fields = ["line_1", "line_2", "city", "province", "post_code", "country"]

        parent_model = JuristicPersonModel
        foreign_key_field = "postal_address"

        widgets = {
            "province": autocomplete.ListSelect2(),
            "country": autocomplete.ListSelect2(),
        }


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
        fields = ["tax_number", "vat_number", "resident_status", "fica_compliant", "bee_compliant"]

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
            "race",
            # JuristicPersonMixin
            "resident_status",
            "tax_number",
            "vat_number",
            "fica_compliant",
            "bee_compliant",
        ]

        widgets = {
            "date_of_birth": django.forms.TextInput(attrs={"type": "date"}),
            "date_of_death": django.forms.TextInput(attrs={"type": "date"}),
            "date_of_insolvency": django.forms.TextInput(attrs={"type": "date"}),
            "race": autocomplete.ListSelect2(),
            "identifier_type": autocomplete.ListSelect2(),
            "nationality": autocomplete.ListSelect2(),
            "resident_status": autocomplete.ListSelect2()
        }

        parent_model = Client
        foreign_key_field = JURISTIC_PERSON_INDIVIDUAL
        nested_forms = [
            BankAccountForm,
            ResidentialAddressForm,
            PostalAddressForm,
            ContactForm,
            # ReferralForm,
        ]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        current_user = get_current_authenticated_user()
        self.fields[
            "fica_compliant"
        ].disabled = current_user and not current_user.has_perm(
            "clients.approve_client"
        )


class CompanyForm(JuristicPersonFormMixin, NestedModelForm):
    class Meta:
        model = Company
        fields = [
            "name",
            "registration_number",
            "resident_status",
            # JuristicPersonMixin
            "tax_number",
            "vat_number",
            "tax_year_end",
            "fica_compliant",
            "bee_compliant",
        ]

        widgets = {"resident_status": autocomplete.ListSelect2()}

        parent_model = Client
        foreign_key_field = JURISTIC_PERSON_COMPANY
        nested_forms = [
            BankAccountForm,
            ResidentialAddressForm,
            PostalAddressForm,
            ContactForm,
            # ReferralForm,
        ]


class TrustForm(JuristicPersonFormMixin, NestedModelForm):
    class Meta:
        model = Trust
        fields = [
            "name",
            "trust_number",
            "resident_status",
            "tax_number",
            "tax_year_end",
            "vat_number",
            # JuristicPersonMixin
            "fica_compliant",
            "bee_compliant",
        ]

        widgets = {"resident_status": autocomplete.ListSelect2()}

        parent_model = Client
        foreign_key_field = JURISTIC_PERSON_TRUST
        nested_forms = [
            BankAccountForm,
            ResidentialAddressForm,
            PostalAddressForm,
            ContactForm,
            # ReferralForm,

        ]


class ClientForm(NestedModelForm):
    account_id = CharField(max_length=36, label="Account ID", required=False)
    referral_code = CharField(label="Referral Code", required=False)
    access_group = ModelMultipleChoiceField(queryset=ClientAccessGroup.objects.all(), required=False)
    clear_access_groups = BooleanField(label="Remove client from all access groups", required=False)

    class Meta:
        model = Client

        fields = [
            # "user",
            "client_group",
            "channel",
            "start",
            "end",
            "client_id",
            "account_id",
            "registry_sync_active",
            "registry_status",
            "dwt_exemption_code",
            "dwt_percentage",
            # "juristic_person_individual",
            # "juristic_person_company",
            "terms_accepted",
            "mandate_approved_at",
            "pip_status",
            "referral_code",
            "referred_by",
            "date_referred",
            "mandate_signature_mode",
            "access_group",
            "clear_access_groups"
        ]

        abstract = True

        widgets = {
            "start": django.forms.TextInput(
                attrs={"type": "date", "readonly": "readonly"}
            ),
            "end": django.forms.TextInput(attrs={"type": "date"}),
            "client_group": autocomplete.ListSelect2(),
            "channel": autocomplete.ListSelect2(),
            "mandate_approved_at": django.forms.TextInput(
                attrs={"readonly": "readonly"}
            ),
            "access_group": django.forms.CheckboxSelectMultiple(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        current_user = get_current_authenticated_user()

        # Disable system-assigned fields
        self.fields["client_id"].disabled = True
        self.fields["account_id"].disabled = True
        self.fields["referral_code"].disabled = True
        self.initial["account_id"] = self.instance.account_id
        self.initial["referral_code"] = self.instance.referral_code

        client = kwargs.get('instance', None)
        if client:
            self.fields['access_group'].initial = client.clientaccessgroup_set.all()

        self.fields[
            "registry_sync_active"
        ].disabled = current_user and not current_user.has_perm(
            "clients.approve_client"
        )
        self.fields["registry_status"].disabled = True

    def clean_start(self):
        instance = getattr(self, "instance", None)
        if instance and instance.id:
            return instance.start
        else:
            return self.cleaned_data["start"]


class IndividualClientForm(ClientForm):
    class Meta(ClientForm.Meta):
        nested_forms = [UserForm, IndividualForm]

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
        if instance is None and initial in EMPTY_VALUES:
            initial = {"dwt_percentage": Client.DEFAULT_DWT_PERCENTAGE}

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


class CompanyClientForm(ClientForm):
    class Meta(ClientForm.Meta):
        nested_forms = [UserForm, CompanyForm]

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
        if instance is None and initial in EMPTY_VALUES:
            initial = {"dwt_percentage": Client.DEFAULT_DWT_PERCENTAGE}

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


class TrustClientForm(ClientForm):
    class Meta(ClientForm.Meta):
        nested_forms = [UserForm, TrustForm]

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
        if instance is None and initial in EMPTY_VALUES:
            initial = {"dwt_percentage": Client.DEFAULT_DWT_PERCENTAGE}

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
            Field("file", widget=ClearableFileInput),
            Field("status", css_class="custom-select"),
        )

        if read_only:
            for field in field_set:
                field.attrs["disabled"] = ""

        self.layout = Layout(field_set)

        self.form_id = "document-list-form"


class CashInstructionForm(ModelForm):
    class Meta:
        model = CashInstruction
        fields = ["account", "type", "amount"]


    def _check_if_bank_verification_enabled(self):
        from sharekiosk_backend.paysoft.models import BankAccountVerificationIntegration

        verification_integration_enabled = BankAccountVerificationIntegration.objects.first()
        if verification_integration_enabled and verification_integration_enabled.enabled:
            return True
        return False

    def _check_if_account_verified(self, account):
        if account:
            verification_status = account.client.juristic_person.bank_account.last_verified_status
            if verification_status == "approved":
                return True
        return False

    def clean(self):
        cleaned_data = super().clean()

        cash_instruction_type = cleaned_data.get("type")
        account = cleaned_data.get("account")
        if self._check_if_bank_verification_enabled():
            if cash_instruction_type == CashInstruction.TYPE_CHOICES.withdraw \
                    and not self._check_if_account_verified(account):
                message = "Cash Instruction submission failed. Please ensure the client's bank account " \
                    "verification / re-verification process is complete and try again."

                raise ValidationError(message)

        return cleaned_data


class CashWithdrawalInstructionInfoForm(ModelForm):
    class Meta:
        model = CashWithdrawalInstructionInfo
        fields = ["cash_withdrawal_instruction", "requested_amount", "vat_amount", "withdrawal_fee_amount",
                  "total_withdrawal_charges", "net_amount"]


class CashInstructionFormHelper(FormHelper):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.form_class = "form-inline"

        self.layout = Layout(
            Field("type", css_class="custom-select", wrapper_class="col-md-3"),
            Div("amount", css_class="col-md-9"),
        )


class MarketOrderForm(ModelForm):
    good_till_date = ChoiceField(
        label="Good till date",
        choices=MarketOrder.GOOD_TILL_DATE_CHOICES,
        help_text="Required. How long this order will be valid for.",
    )

    security = ModelChoiceField(
        queryset=Security.objects.all().exclude(
            trading_status__status=SecurityTradingStatus.TRADING_STATUS.de_listed
        ),
        widget=autocomplete.ModelSelect2(
            attrs={"data-placeholder": _("Security name or symbol")}
        ),
    )

    class Meta:
        model = MarketOrder
        fields = ["account", "security", "side", "quantity", "price"]

    def __init__(self, *args, **kwargs):
        """
        Wait until the form is being constructed before setting the widget URL.

        Avoids referential import issues on 'reverse' method call.
        :param args: The standard form arguments.
        :param kwargs: The standard form keyword arguments.
        """
        super().__init__(*args, **kwargs)
        self.fields["security"].widget.url = reverse("market:autocomplete")

    def clean_quantity(self):
        data = self.cleaned_data["quantity"]
        if data.as_tuple().exponent != 0:
            raise ValidationError(
                _("Quantity must be a whole number and cannot contain any decimals.")
            )

        return data

    def clean_good_till_date(self):
        data = self.cleaned_data["good_till_date"]
        self.instance.set_order_expiration(good_till_date=data)


class MarketOrderFormHelper(FormHelper):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.layout = Layout(
            Div(
                Div(
                    Field("security", wrapper_class="col-md-7"),
                    Field(
                        "good_till_date",
                        css_class="custom-select",
                        wrapper_class="col-md-5",
                    ),
                    css_class="row",
                ),
                Div(
                    Field("side", css_class="custom-select", wrapper_class="col-md-2"),
                    Div("quantity", css_class="col-md-5"),
                    Div("price", css_class="col-md-5"),
                    css_class="row",
                ),
                css_class="col",
            )
        )
