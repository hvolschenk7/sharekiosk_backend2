import base64
import datetime

import phonenumbers
from django.core.files.uploadedfile import SimpleUploadedFile
from django.conf import settings
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from django_countries.serializers import CountryFieldMixin
from phonenumber_field.validators import validate_international_phonenumber
from phonenumbers import NumberParseException
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.fields import empty

from sharekiosk_backend.clients.forms import (
    IndividualClientForm,
    TrustClientForm,
    CompanyClientForm,
)
from sharekiosk_backend.clients.views import (
    _remove_alternate_contact_form_if_empty,
    _delete_alternate_contact_instance_if_empty,
)
from sharekiosk_backend.core.forms import NestedModelForm
from sharekiosk_backend.core.utils import rec_merge
from sharekiosk_backend.clients import models
from sharekiosk_backend.clients.models import (
    JuristicPersonMixin,
    Individual,
    Company,
    Trust,
    JURISTIC_PERSON_INDIVIDUAL,
    JURISTIC_PERSON_TRUST,
    JURISTIC_PERSON_COMPANY,
    Bank,
    Document,
    DocumentType,
    MarketOrder,
    CashWithdrawalInstructionInfo,
    BankAccountVerification
)
from sharekiosk_backend.core.api.serializers import (
    FlatJSONSerializer,
    UniqueFieldsMixin,
    DataProcessingSerializerMixin,
    BrokerValidationSerializerMixin,
)
from sharekiosk_backend.users.api.serializers import UserSerializerV2

DEFAULT_NONE = _("(none provided)")


def validate_phone_number(value):
    """
    Convert national phone numbers to international phone numbers, and run through standard Django
    international phone number field validation routines.

    :param value: Phone number
    :return: The phone number in international format, with country dialing codes added etc.
    """
    if value is None or len(value) == 0:
        return value

    try:
        number = phonenumbers.parse(value, region="ZA")
        international_number = phonenumbers.format_number(
            number, phonenumbers.PhoneNumberFormat.INTERNATIONAL
        )
        validate_international_phonenumber(
            international_number
        )  # Run number through standard field validation

        return international_number

    except NumberParseException as e:
        raise ValidationError(
            f"Invalid phone number: {e._msg}", code="invalid_phone_number"
        )


class BankSerializerV2(
    FlatJSONSerializer, UniqueFieldsMixin, serializers.ModelSerializer
):

    created_by = serializers.SlugRelatedField(read_only=True, slug_field="username")
    modified_by = serializers.SlugRelatedField(read_only=True, slug_field="username")

    class Meta:
        model = models.Bank
        fields = (
            "start",
            "end",
            "name",
            "created",
            "created_by",
            "modified",
            "modified_by",
        )

        extra_kwargs = {
            "created": {"read_only": True},
            "modified": {"read_only": True},
        }


class BankAccountSerializerV2(
    FlatJSONSerializer, CountryFieldMixin, serializers.ModelSerializer
):

    bank_name = BankSerializerV2()

    created_by = serializers.SlugRelatedField(read_only=True, slug_field="username")
    modified_by = serializers.SlugRelatedField(read_only=True, slug_field="username")

    class Meta:
        model = models.BankAccount
        fields = (
            "start",
            "end",
            "bank_name",
            "account_holder",
            "account_number",
            "branch",
            "branch_code",
            "last_verified_at",
            "last_verified_status",
            "last_rejected_reason",
            "created",
            "created_by",
            "modified",
            "modified_by",
        )
        extra_kwargs = {
            "created": {"read_only": True},
            "modified": {"read_only": True},
        }

class CashInstructionSerializerV2(
    DataProcessingSerializerMixin, serializers.ModelSerializer
):

    created_by = serializers.SlugRelatedField(read_only=True, slug_field="username")
    modified_by = serializers.SlugRelatedField(read_only=True, slug_field="username")

    class Meta:
        model = models.CashInstruction
        fields = (
            "account",
            "type",
            "amount",
            "status",
            "status_message",
            "prelist",
            "created",
            "created_by",
            "modified",
            "modified_by",
        )

        extra_kwargs = {
            "status_message": {"required": False},
            "prelist": {"required": False},
            "created": {"read_only": True},
            "modified": {"read_only": True},
        }

    def validate(self, attrs):
        # See https://www.django-rest-framework.org/community/3.0-announcement/#differences-between-modelserializer-validation-and-modelform  # noqa: E501
        instance = self.Meta.model(**attrs)
        instance.clean()
        return attrs

    def to_representation(self, instance):
        ret = super().to_representation(instance)

        ret["client_name"] = instance.account.client.get_full_name()
        ret["type"] = instance.get_type_display()
        ret["amount"] = f"{format(float(ret['amount']), '.2f')}"
        ret["status"] = instance.get_status_display()

        return ret


class CashWithdrawalInstructionInfoSerializerV2(serializers.ModelSerializer):

    created_by = serializers.SlugRelatedField(read_only=True, slug_field="username")
    modified_by = serializers.SlugRelatedField(read_only=True, slug_field="username")

    class Meta:
        model = models.CashWithdrawalInstructionInfo
        fields = '__all__'

    extra_kwargs = {
            "created": {"read_only": True},
            "modified": {"read_only": True},
        }


class ResidentialAddressSerializerV2(FlatJSONSerializer, serializers.ModelSerializer):

    created_by = serializers.SlugRelatedField(read_only=True, slug_field="username")
    modified_by = serializers.SlugRelatedField(read_only=True, slug_field="username")

    class Meta:
        model = models.ResidentialAddress
        fields = (
            "start",
            "end",
            "line_1",
            "line_2",
            "province",
            "city",
            "post_code",
            "country",
            "created",
            "created_by",
            "modified",
            "modified_by",
        )

        extra_kwargs = {
            "created": {"read_only": True},
            "modified": {"read_only": True},
        }


class PostalAddressSerializerV2(FlatJSONSerializer, serializers.ModelSerializer):

    created_by = serializers.SlugRelatedField(read_only=True, slug_field="username")
    modified_by = serializers.SlugRelatedField(read_only=True, slug_field="username")

    class Meta:
        model = models.PostalAddress
        fields = (
            "start",
            "end",
            "line_1",
            "line_2",
            "province",
            "city",
            "post_code",
            "country",
            "created",
            "created_by",
            "modified",
            "modified_by",
        )

        extra_kwargs = {
            "created": {"read_only": True},
            "modified": {"read_only": True},
        }


class AlternateContactSerializerV2(FlatJSONSerializer, serializers.ModelSerializer):

    created_by = serializers.SlugRelatedField(read_only=True, slug_field="username")
    modified_by = serializers.SlugRelatedField(read_only=True, slug_field="username")

    class Meta:
        model = models.AlternateContact
        fields = (
            "start",
            "end",
            "name",
            "phone",
            "email",
            "address",
            "relationship",
            "created",
            "created_by",
            "modified",
            "modified_by",
        )

        # We allow blank values in the serializer as this will enable use to signal
        # that an existing alternate contact, that is linked to a main contact, needs
        # to be deleted.
        extra_kwargs = {
            "name": {"allow_blank": True},
            "created": {"read_only": True},
            "modified": {"read_only": True},
        }

    def __init__(self, instance=None, data=empty, **kwargs):
        super().__init__(instance=instance, data=data, **kwargs)

        # We'll re-format the phone number in a custom validator - remove 'validate_international_phonenumber'.
        self.fields["phone"].validators = [
            validator
            for validator in self.fields["phone"].validators
            if validator is not validate_international_phonenumber
        ]

    def validate_phone(self, value):
        return validate_phone_number(value)


class ContactSerializerV2(FlatJSONSerializer, serializers.ModelSerializer):

    created_by = serializers.SlugRelatedField(read_only=True, slug_field="username")
    modified_by = serializers.SlugRelatedField(read_only=True, slug_field="username")

    alternate_contact = AlternateContactSerializerV2(required=False, allow_null=True)

    class Meta:
        model = models.Contact
        fields = (
            "start",
            "end",
            "first_name",
            "middle_name",
            "last_name",
            "cell_phone",
            "home_phone",
            "work_phone",
            "email_address",
            "alternate_contact",
            "created",
            "created_by",
            "modified",
            "modified_by",
        )

        extra_kwargs = {
            "created": {"read_only": True},
            "modified": {"read_only": True},
        }

    def __init__(self, instance=None, data=empty, **kwargs):
        super().__init__(instance=instance, data=data, **kwargs)

        # We'll re-format the phone number in a custom validator - remove 'validate_international_phonenumber'.
        for phone_field in ["cell_phone", "home_phone", "work_phone"]:
            self.fields[phone_field].validators = [
                validator
                for validator in self.fields[phone_field].validators
                if validator is not validate_international_phonenumber
            ]

    def validate_cell_phone(self, value):
        return validate_phone_number(value)

    def validate_home_phone(self, value):
        return validate_phone_number(value)

    def validate_work_phone(self, value):
        return validate_phone_number(value)


class JuristicPersonSerializerV2(
    FlatJSONSerializer, CountryFieldMixin, serializers.ModelSerializer
):
    """
    Injects a 'type' field into the data representation so that users of the API will know which type of client it is
    dealing with. Also provides a handy "label" that can be used when rendering the juristic person in user interfaces.
    """

    contact = ContactSerializerV2()

    bank_account = BankAccountSerializerV2()
    residential_address = ResidentialAddressSerializerV2()
    postal_address = PostalAddressSerializerV2(allow_null=True)

    class Meta:
        abstract = True
        fields = (
            "contact",
            "tax_number",
            "vat_number",
            "resident_status",
            "fica_compliant",
            "bank_account",
            "residential_address",
            "postal_address",
        )

    def to_representation(self, instance):
        ret = super().to_representation(instance)

        ret["type"] = instance.type
        ret["label"] = instance.get_full_name()

        return ret


class IndividualSerializerV2(JuristicPersonSerializerV2, serializers.ModelSerializer):

    created_by = serializers.SlugRelatedField(read_only=True, slug_field="username")
    modified_by = serializers.SlugRelatedField(read_only=True, slug_field="username")

    class Meta:
        model = models.Individual
        fields = (
            "start",
            "end",
            "contact",
            "tax_number",
            "vat_number",
            "resident_status",
            "fica_compliant",
            "bank_account",
            "residential_address",
            "postal_address",
            "identifier",
            "identifier_type",
            "date_of_birth",
            "date_of_death",
            "date_of_insolvency",
            "nationality",
            "created",
            "created_by",
            "modified",
            "modified_by",
        )

        extra_kwargs = {
            "date_of_death": {"read_only": True},
            "date_of_insolvency": {"read_only": True},
            "created": {"read_only": True},
            "modified": {"read_only": True},
        }

    def validate(self, attrs):
        attrs = super().validate(attrs)
        # We use a form to save Client instances, so need to ensure that read-only fields are
        # added to the form again so that existing values are retained and not blanked out.
        try:
            attrs["date_of_death"] = self.instance.date_of_death
        except AttributeError:
            # Instance not available - ok
            pass

        try:
            attrs["date_of_insolvency"] = self.instance.date_of_insolvency
        except AttributeError:
            # Instance not available - ok
            pass

        return attrs


class MarketOrderListInputSerializerV2(serializers.Serializer):

    status = serializers.CharField(required=False, allow_null=True, default=None)
    start = serializers.DateTimeField(required=False, allow_null=True, default=None)
    end = serializers.DateTimeField(required=False, allow_null=True, default=None)

    def validate_start(self, value):
        try:
            # Convert datetime to earliest time for the given date
            dt = datetime.datetime.combine(value, datetime.time.min)
            return timezone.make_aware(dt, timezone=settings.DEFAULT_UTC_TIMEZONE)
        except TypeError as e:
            if value is None:
                # Not a valid date, use as-is
                return value

            raise e

    def validate_end(self, value):
        try:
            # Convert datetime to latest time for the given date
            dt = datetime.datetime.combine(value, datetime.time.max)
            return timezone.make_aware(dt, timezone=settings.DEFAULT_UTC_TIMEZONE)
        except TypeError as e:
            if value is None:
                # Not a valid date, use as-is
                return value

            raise e


class MarketOrderListSerializerV2(serializers.ModelSerializer):
    # Lightweight serializer for displaying long lists of orders.
    class Meta:
        model = models.MarketOrder
        fields = (
            "id",
            "security",
            "side",
            "quantity",
            "quantity_filled",
            "quantity_remaining",
            "price",
            "status",
            "start_date",
            "created",
        )

    def to_representation(self, instance):
        ret = super().to_representation(instance)

        ret["symbol"] = instance.security.symbol
        ret["side_display"] = instance.get_side_display()
        ret["status_display"] = instance.get_status_display()

        return ret


class MarketOrderSerializerV2(
    DataProcessingSerializerMixin, MarketOrderListSerializerV2
):

    created_by = serializers.SlugRelatedField(read_only=True, slug_field="username")
    modified_by = serializers.SlugRelatedField(read_only=True, slug_field="username")

    class Meta(MarketOrderListSerializerV2.Meta):
        fields = MarketOrderListSerializerV2.Meta.fields + (
            "account",
            "time_in_force",
            "expire_date",
            "transact_time",
            "status_text",
            "created",
            "created_by",
            "modified",
            "modified_by",
        )

        extra_kwargs = {
            "created": {"read_only": True},
            "modified": {"read_only": True},
        }

    def validate(self, attrs):
        # See https://www.django-rest-framework.org/community/3.0-announcement/#differences-between-modelserializer-validation-and-modelform  # noqa: E501
        instance = self.Meta.model(**attrs)
        instance.clean()
        return attrs

    def _to_internal_value_pre(self, data):
        ret = super()._to_internal_value_pre(data)

        # Set order term if not specified
        if (
            ret.setdefault(
                "good_till_date", MarketOrder.GOOD_TILL_DATE_CHOICES.two_weeks
            )
            == MarketOrder.GOOD_TILL_DATE_CHOICES.day
        ):
            ret["time_in_force"] = MarketOrder.TIME_IN_FORCE_CHOICES.day
        else:
            ret["time_in_force"] = MarketOrder.TIME_IN_FORCE_CHOICES.till_date

        ret["expire_date"] = (
            timezone.now() + datetime.timedelta(days=int(ret["good_till_date"]))
        ).date()

        return ret

    def to_representation(self, instance):
        ret = super().to_representation(instance)

        ret["good_till_date"] = instance.get_good_till_date_display()

        ret["security_desc"] = instance.security.security_desc
        ret["trade_value_estimate"] = instance.trade_value_estimate

        return ret


class CompanySerializerV2(JuristicPersonSerializerV2, serializers.ModelSerializer):
    class Meta:
        model = models.Company
        fields = (
            "start",
            "end",
            "contact",
            "tax_number",
            "vat_number",
            "resident_status",
            "fica_compliant",
            "bank_account",
            "residential_address",
            "postal_address",
            "registration_number",
            "name",
            "tax_year_end",
        )


class TrustSerializerV2(JuristicPersonSerializerV2, serializers.ModelSerializer):

    created_by = serializers.SlugRelatedField(read_only=True, slug_field="username")
    modified_by = serializers.SlugRelatedField(read_only=True, slug_field="username")

    class Meta:
        model = models.Trust
        fields = (
            "start",
            "end",
            "contact",
            "tax_number",
            "vat_number",
            "resident_status",
            "fica_compliant",
            "bank_account",
            "residential_address",
            "postal_address",
            "trust_number",
            "name",
            "tax_year_end",
            "created",
            "created_by",
            "modified",
            "modified_by",
        )

        extra_kwargs = {
            "created": {"read_only": True},
            "modified": {"read_only": True},
        }


class ClientSerializerMixin:
    """
    Handles serialization of clients for various juristic person types by:

        1. Setting a 'type' field to show the juristic person (individual, company, trust, etc.).
        2. Adding / removing fields based on the juristic person type
        3. Creating / modifying Client instances, using a Django form to perform all field-level validation.

    It is debatable whether the increased complexity that is introduced by using form-level validations for
    serialization via (3) above is justified. This complexity reaches breathtaking proportions when we then also
    introduce nested models, which need to be flattened and re-nested every time that we want to save a model instance
    via the form.

    django-rest-framework recommends just manually coding in all of the validations as part of the serializer, and
    there are 3rd part packages that make this easier for nested models.

    See: https://github.com/beda-software/drf-writable-nested

    The main motivation for the current approach is that it allows us to re-use the work that was done to make it
    possible to edit nested models as part of a single Django form via `NestedModelForm`. This in turn allows us to
    make use of django-crispy-forms even for nested models, so there is some utility in being able to leverage
    that implementation here.
    """

    def __init__(self, instance=None, data=empty, **kwargs):

        if instance is not None or data != empty:
            self._set_juristic_person_type(instance, data)

        super().__init__(instance=instance, data=data, **kwargs)

    def create(self, validated_data):
        """Use a Django form to create the models."""
        return self._submit_form(validated_data)

    def update(self, instance, validated_data):
        """Use a Django form to update the models."""
        # Doing update - pull the current instance field values into form as well. This simulates
        # HTML form submission behaviour, where the entire form will always be filled in.
        validated_data = rec_merge(self.to_internal_value(self.data), validated_data)

        # WORKAROUND: Django memoizes `self.data` (via `self._data`) when it is first called. Since we are doing an
        # update, and we want users to be able to get access to and work with the UPDATED data, we forcibly clear the
        # memoized attribute so that it will be re-calculated on the next access.
        #
        # See: https://github.com/a-trade-brokerage/sharekiosk_backend/pull/258 for details.
        try:
            del self._data
        except AttributeError:
            pass

        return self._submit_form(validated_data, instance=instance)

    def _prune_juristic_person_type_fields(self, unselected_types):
        """
        Removes the relevant client type fields from the serializer. This ensures that only fields
        for one specific client type will be serialized.

        :param unselected_types: The client types that should not be serialized.
        """
        if unselected_types != JuristicPersonMixin.get_configured_person_types():
            # Type was set, commit changes
            try:
                all(map(self.fields.pop, unselected_types))
            except KeyError:
                # Fields have already been updated - ignore
                pass

    def _set_juristic_person_type(self, instance=None, data=empty):
        """
        Tries to figure out what type of client model to use based on the juristic person type.
        """

        unselected_types = JuristicPersonMixin.get_configured_person_types()

        if instance is not None:
            # Update type based on instance
            self.fields.type = instance.type
            unselected_types.remove(instance.juristic_person_field_name)

        self._prune_juristic_person_type_fields(unselected_types)

        if all(
            juristic_person_type in self.fields
            for juristic_person_type in JuristicPersonMixin.get_configured_person_types()
        ):
            raise ValidationError(
                _("Could not determine the type of client for this client record."),
                code="invalid_juristic_person_type",
            )

    def _get_client_form_for_juristic_person_type(self):
        """
        Retrieves the relevant form that should be used to validate client data based on the type of client.

        :return: The client form for this client type.
        """
        if all(
            juristic_person_type in self.fields.keys()
            for juristic_person_type in JuristicPersonMixin.get_configured_person_types()
        ):
            # Client type fields have not been filtered yet, do so now.
            self._set_juristic_person_type(instance=self.instance, data=self.data)

        forms = set()

        if JURISTIC_PERSON_INDIVIDUAL in self.fields:
            forms.add(IndividualClientForm)

        if JURISTIC_PERSON_COMPANY in self.fields:
            forms.add(CompanyClientForm)

        if JURISTIC_PERSON_TRUST in self.fields:
            forms.add(TrustClientForm)

        if len(forms) != 1:
            raise ValidationError(
                _(
                    "Could not determine which form to use for serializing client record."
                ),
                code="invalid_juristic_person_type",
            )

        return forms.pop()

    def _form_data_to_representation_pre(self, form_data):
        """
        Do any last-minute conversion that might be necessary to get the serialized JSON data ready to be
        filled in on the form.

        :param form_data: validated JSON data for this client.
        :return: converted data, ready to be used to populate the form.
        """
        for k, v in {**form_data}.items():
            # Remove read-only values
            if (
                k.endswith("created_by")
                or k.endswith("modified_by")
                or k.endswith("created")
                or k.endswith("modified")
                or (k.endswith("-start") and k != "client-start")
                or (k.endswith("-end") and k != "client-end")
            ):
                del form_data[k]
                continue

            # Convert None values to empty strings to simulate submission via HTML form.
            if v is None:
                form_data[k] = ""

        # Remove read-only values
        try:
            del form_data["user-last_login"]
        except KeyError:
            # Not set - ignore
            pass

        try:
            form_data["client-start"] = str(form_data["client-start"])
        except KeyError:
            # Start date not defined - ignore.
            pass

        try:
            form_data["client-end"] = str(form_data["client-end"])
        except KeyError:
            # End date not defined - use blank.
            form_data["client-end"] = ""

        form_data["client-client_group"] = form_data[
            "client-client_group"
        ].id  # Use client ID for dropdown

        # Move bank name into the 'bank_account' section
        form_data["bank_account-bank_name"] = str(
            Bank.objects.values_list("id", flat=True).get(
                name=(form_data["bank_name-name"])
            )
        )
        del form_data["bank_name-name"]

        try:
            form_data[f"{JURISTIC_PERSON_INDIVIDUAL}-identifier_type"] = form_data[
                f"{JURISTIC_PERSON_INDIVIDUAL}-identifier_type"
            ].id  # Use object ID for identifier type.
        except KeyError:
            # Type not set - ignore
            pass

        try:
            form_data[f"{JURISTIC_PERSON_INDIVIDUAL}-date_of_birth"] = form_data[
                f"{JURISTIC_PERSON_INDIVIDUAL}-date_of_birth"
            ].strftime(
                "%Y-%m-%d"
            )  # Convert date to text string representation
        except KeyError:
            # Birth date not available - ignore
            pass

        for juristic_person_type in [JURISTIC_PERSON_COMPANY, JURISTIC_PERSON_TRUST]:
            try:
                # Set dropdown values for tax year end (date + month)
                form_data[f"{juristic_person_type}-tax_year_end_0"] = form_data[
                    f"{juristic_person_type}-tax_year_end"
                ].day
                form_data[f"{juristic_person_type}-tax_year_end_1"] = form_data[
                    f"{juristic_person_type}-tax_year_end"
                ].month

                del form_data[f"{juristic_person_type}-tax_year_end"]
            except KeyError:
                # No tax year end
                pass

        try:
            if form_data["client-dwt_exemption_code"] == "0":
                form_data[
                    "client-dwt_exemption_code"
                ] = ""  # Enter blank exemption code for individual clients.
        except KeyError:
            # No DWT exemption code - ignore
            pass

        return form_data

    def _submit_form(self, validated_data, instance=None):
        """
        Prefer using the custom form for saving nested model instances, as opposed to something like
        drf-writable-nested (see: https://github.com/beda-software/drf-writable-nested).

        This ensures that the validation performed by the backend system (via forms) and API clients (via serializers)
        will always remain in sync.
        """
        # Simulate HTML form submissions, which always consists of flat key / value pairs and not nested JSON.
        form_data = self.flatten_json_data(
            validated_data, root_prefix=self.get_form_prefix()
        )  # HTML form data cannot be nested.

        form_data = self._form_data_to_representation_pre(form_data)

        # Bind the client data to the Client form.
        form_class = self._get_client_form_for_juristic_person_type()

        form = form_class(data=form_data, instance=instance)
        forms = form.get_nested_forms(data=form_data, instance=instance)

        # Check if any alternate contact details are provided.
        # By removing the form, we ensure that any existing alternate contacts for this juristic
        # person will be deleted when we save.
        forms = _remove_alternate_contact_form_if_empty(forms)

        errors = {}
        for form in forms.values():
            # Run through all of the form validations
            if not form.is_valid():
                errors[form.Meta.model.__name__] = {form.prefix: form.errors}

        if errors:
            raise serializers.ValidationError(errors)

        instance = NestedModelForm.save_forms(forms)
        _delete_alternate_contact_instance_if_empty(forms)

        return instance

    def _to_internal_value_pre(self, data):
        ret = super()._to_internal_value_pre(data)

        self._set_juristic_person_type(self.instance, data)
        return ret


class ClientSerializerV2(
    BrokerValidationSerializerMixin,
    FlatJSONSerializer,
    ClientSerializerMixin,
    serializers.ModelSerializer,
):
    """
    Version 2 of the Client serializer - outputs JSON in the same format as stored internally for the 'Client'
    model.
    """

    user = UserSerializerV2()
    juristic_person_individual = IndividualSerializerV2(allow_null=True, required=False)
    juristic_person_company = CompanySerializerV2(allow_null=True, required=False)
    juristic_person_trust = TrustSerializerV2(allow_null=True, required=False)
    referred_by = serializers.PrimaryKeyRelatedField(queryset=models.Client.objects.values_list('id', flat=True),
                                                     allow_null=True, required=False)

    created_by = serializers.SlugRelatedField(read_only=True, slug_field="username")
    modified_by = serializers.SlugRelatedField(read_only=True, slug_field="username")

    class Meta:
        model = models.Client
        fields = (
            "uuid",
            "start",
            "end",
            "user",
            "client_id",
            "accounts",
            "channel",
            "client_group",
            "dwt_exemption_code",
            "dwt_percentage",
            JURISTIC_PERSON_INDIVIDUAL,
            JURISTIC_PERSON_COMPANY,
            JURISTIC_PERSON_TRUST,
            "terms_accepted",
            "registry_status",
            "created",
            "created_by",
            "modified",
            "modified_by",
            "mandate_approved_at",
            "pip_status",
            "referral_code",
            "referred_by",
            "date_referred",
            "mandate_signature_mode",
        )

        extra_kwargs = {
            "accounts": {"read_only": True},
            "created": {"read_only": True},
            "modified": {"read_only": True},
        }

    @property
    def flat_data(self):
        ret = super().data

        juristic_person = ret.pop("juristic_person")
        ret[f"juristic_person_{self.instance.type}"] = juristic_person

        return self.flatten_json_data(ret)

    def _set_juristic_person_type(self, instance=None, data=empty):
        """
        Tries to figure out what type of client model to use based on the provided instance and / or data elements.
        """
        if instance is not None:
            # Prefer using the instance if it is available
            return super()._set_juristic_person_type(instance=instance, data=data)

        if data is empty or data is None:
            raise ValidationError(
                _("Could not determine the type of client for this client record."),
                code="invalid_juristic_person_type",
            )

        # Fall back to using data
        unselected_types = JuristicPersonMixin.get_configured_person_types()

        try:
            # Attempt to parse data in regular format, with generic 'juristic_person'
            juristic_person_type = data["juristic_person"]["type"]
        except KeyError:
            try:
                # Attempt to parse data in 'flattened' format
                juristic_person_type = data["type"]
            except KeyError:
                # Attempt to parse data in 'form' format
                for type_ in unselected_types:
                    if any(field.startswith(type_) for field in data.keys()):
                        juristic_person_type = type_.rsplit("_", maxsplit=1)[-1]
                        break
                    else:
                        raise ValidationError(
                            _(
                                "Could not determine the type of client for this client record."
                            ),
                            code="invalid_juristic_person_type",
                        )

        unselected_types.remove(f"juristic_person_{juristic_person_type}")

        self._prune_juristic_person_type_fields(unselected_types)

        if all(
            juristic_person_type in self.fields
            for juristic_person_type in JuristicPersonMixin.get_configured_person_types()
        ):
            raise ValidationError(
                _("Could not determine the type of client for this client record."),
                code="invalid_juristic_person_type",
            )

    def _to_internal_value_pre(self, data):
        """
        Convert the generic 'juristic_person' field to the specific type and copy the juristic person email address
        to the user email address
        """
        ret = {**data}

        email_address = ret.get("email_address", None)

        try:
            juristic_person = ret.pop("juristic_person")
            juristic_person_type = juristic_person.pop("type")

            ret[f"juristic_person_{juristic_person_type}"] = juristic_person

            email_address = juristic_person["contact"]["email_address"]
        except KeyError:
            pass

        ret = super()._to_internal_value_pre(ret)

        try:
            if not ret["user"].get("email", None):
                ret["user"]["email"] = email_address
        except KeyError:
            # Try parsing flattened format
            ret["email"] = email_address

        return ret

    def validate(self, attrs):
        attrs = super().validate(attrs)

        try:
            if (
                self.instance
                and self.instance.account_id != self.initial_data["account_id"]
            ):
                # Don't allow changing the linked Account via serialization
                raise ValidationError(
                    detail={
                        "account_id": f"Account registry ID '{self.initial_data['account_id']}' "
                        f"in message does not match ID '{self.instance.account_id}' that is currently linked "
                        f"to this Client."
                    },
                    code="account_id_mismatch",
                )
        except KeyError:
            # 'account_id' not provided - ignore
            pass

        return attrs

    def _form_data_to_internal_value_pre(self, form_data):
        # Remove blank / empty date fields
        for date_field in [
            "client-end",
            f"{JURISTIC_PERSON_INDIVIDUAL}-date_of_birth",
            f"{JURISTIC_PERSON_INDIVIDUAL}-date_of_death",
            f"{JURISTIC_PERSON_INDIVIDUAL}-date_of_insolvency",
        ]:
            if form_data[date_field] == "":
                form_data[date_field] = empty

        form_data["bank_name"] = {"name": form_data["bank_account-bank_name"]}
        form_data["bank_account-bank_name"] = form_data["bank_name"]

        try:
            form_data[f"{JURISTIC_PERSON_COMPANY}-tax_year_end_0"] = form_data[
                f"{JURISTIC_PERSON_COMPANY}-tax_year_end"
            ].day
            form_data[f"{JURISTIC_PERSON_COMPANY}-tax_year_end_1"] = form_data[
                f"{JURISTIC_PERSON_COMPANY}-tax_year_end"
            ].month

            del form_data[f"{JURISTIC_PERSON_COMPANY}-tax_year_end"]
        except KeyError:
            # No tax year end
            pass

        try:
            form_data[f"{JURISTIC_PERSON_TRUST}-tax_year_end_0"] = form_data[
                f"{JURISTIC_PERSON_TRUST}-tax_year_end"
            ].day
            form_data[f"{JURISTIC_PERSON_TRUST}-tax_year_end_1"] = form_data[
                f"{JURISTIC_PERSON_TRUST}-tax_year_end"
            ].month

            del form_data[f"{JURISTIC_PERSON_TRUST}-tax_year_end"]
        except KeyError:
            # No tax year end
            pass

        return form_data

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        ret["juristic_person"] = ret.pop(instance.juristic_person_field_name)

        try:
            # Only cater for a single account
            ret["account"] = ret["accounts"][0]
        except IndexError:
            # No account available
            ret["account"] = None

        del ret["accounts"]

        return ret


class DocumentSerializerV2(DataProcessingSerializerMixin, serializers.ModelSerializer):
    """
    Serializer for FICA documents.

    NOTE: The following additional fields need to be provided during de-serialization in order to create a new file:

        file_name: the name of hte file
        file_type: the file's MIME type
        file_content: the file's content, encoded as a base64 string
    """

    type = serializers.SlugRelatedField(
        queryset=DocumentType.objects, slug_field="type"
    )

    juristic_person_individual = serializers.SlugRelatedField(
        required=False, queryset=Individual.objects, slug_field="identifier"
    )
    juristic_person_company = serializers.SlugRelatedField(
        required=False, queryset=Company.objects, slug_field="registration_number"
    )
    juristic_person_trust = serializers.SlugRelatedField(
        required=False, queryset=Trust.objects, slug_field="trust_number"
    )

    created_by = serializers.SlugRelatedField(read_only=True, slug_field="username")
    modified_by = serializers.SlugRelatedField(read_only=True, slug_field="username")

    class Meta:
        model = Document
        fields = (
            "type",
            "file",  # <- We'll create this dynamically based on the file information provided
            "status",
            JURISTIC_PERSON_INDIVIDUAL,
            JURISTIC_PERSON_COMPANY,
            JURISTIC_PERSON_TRUST,
            "created",
            "created_by",
            "modified",
            "modified_by",
        )

        extra_kwargs = {
            "created": {"read_only": True},
            "modified": {"read_only": True},
        }

    def _filter_person_type_fields(self, unselected_types):
        """
        Removes the relevant juristic_person type fields from the serializer. This ensures that only fields
        for one specific person type will be serialized.

        :param unselected_types: The person types that should not be serialized.
        """
        if unselected_types != JuristicPersonMixin.get_configured_person_types():
            # Type was set, commit changes
            try:
                all(map(self.fields.pop, unselected_types))
            except KeyError:
                # Fields have already been updated - ignore
                pass

    def _set_juristic_person_type(self, instance=None, data=empty):
        """
        Tries to figure out what type of juristic_person model this document is attached to.
        """

        unselected_types = JuristicPersonMixin.get_configured_person_types()

        if instance is not None:
            # Update type based on instance
            unselected_types.remove(instance.juristic_person_field_name)

        if data != empty and data is not None:
            for person_type in JuristicPersonMixin.get_configured_person_types():
                if data.get(person_type, empty) is not empty:
                    unselected_types.remove(person_type)

        self._filter_person_type_fields(unselected_types)

        if all(
            person_type in self.fields
            for person_type in JuristicPersonMixin.get_configured_person_types()
        ):
            raise ValidationError(
                _(
                    "Could not determine the type of juristic person for this document record."
                ),
                code="invalid_person_type",
            )

    def _to_internal_value_pre(self, data):
        self._set_juristic_person_type(data=data)
        ret = super()._to_internal_value_pre(data)

        try:
            # Get file content
            file_content = base64.decodebytes(ret["file_content"].encode("utf-8"))

            # Create internal representation of the file.
            uploaded_file = SimpleUploadedFile(
                ret["file_name"], file_content, ret["file_type"]
            )
        except KeyError:
            raise ValidationError(
                _("Missing file information."), code="missing_file_info"
            )

        ret["file"] = uploaded_file  # Inject the newly created file into the ret.

        return ret

    def to_representation(self, instance):
        self._set_juristic_person_type(instance)

        return super().to_representation(instance)


class ClientDocumentSerializerV2(serializers.ModelSerializer):
    """
    Serializer for FICA documents for the client document upload API.

    """
    type_id = serializers.IntegerField(read_only=True)
    type = serializers.SlugRelatedField(
        queryset=DocumentType.objects, slug_field="type"
    )

    juristic_person_individual = serializers.SlugRelatedField(
        required=False, queryset=Individual.objects, slug_field="identifier"
    )
    juristic_person_company = serializers.SlugRelatedField(
        required=False, queryset=Company.objects, slug_field="registration_number"
    )
    juristic_person_trust = serializers.SlugRelatedField(
        required=False, queryset=Trust.objects, slug_field="trust_number"
    )

    created_by = serializers.SlugRelatedField(read_only=True, slug_field="username")
    modified_by = serializers.SlugRelatedField(read_only=True, slug_field="username")

    class Meta:
        model = Document
        fields = (
            "id",
            "type_id",
            "type",
            "file",
            "status",
            JURISTIC_PERSON_INDIVIDUAL,
            JURISTIC_PERSON_COMPANY,
            JURISTIC_PERSON_TRUST,
            "created",
            "created_by",
            "modified",
            "modified_by",
        )
        lookup_field = "type_id"

        extra_kwargs = {
            "created": {"read_only": True},
            "modified": {"read_only": True},
        }


class BankAccountVerificationSerializerV2(serializers.ModelSerializer):
    class Meta:
        model = BankAccountVerification
        fields = (
            "bank_account",
            "bank_name",
            "account_number",
            "system_user_modified"
        )
        extra_kwargs = {
            "created": {"read_only": True},
            "modified": {"read_only": True},
        }
