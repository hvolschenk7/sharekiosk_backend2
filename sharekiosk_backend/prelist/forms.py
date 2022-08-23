from datetime import datetime

import django
from django.core.exceptions import ValidationError
from django.forms import ModelForm, ModelChoiceField
from django.urls import reverse
from django.utils.translation import ugettext_lazy as _

from dal import autocomplete

from sharekiosk_backend.prelist.models import PreList, PreListCommitment
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, Field, Div
from sharekiosk_backend.registry.models import Account
from sharekiosk_backend.market.models import Security, SecurityTradingStatus


class PreListFormHelper(FormHelper):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.form_class = "form-inline"

        self.layout = Layout(
            Div(
                Div(
                Field("security", css_class="", wrapper_class="col-md-8"),
                css_class="row",
                ),
            Div(
                Field("quantity", wrapper_class="col-md-6"),
                Field("price", wrapper_class="col-md-6"),
                css_class="row",
            ),
            Div(
                Field("investment_fee", wrapper_class="col-md-6"),
                Field("vat_fee", wrapper_class="col-md-6"),
                css_class="row",
            ),
            Div(
                Field("start", wrapper_class="col-md-4"),
                Field("end", wrapper_class="col-md-4"),
                Field("listing_date", wrapper_class="col-md-4"),
                css_class="row",
            ),
            Div(
                Field("description", wrapper_class="col-md-12"),
                css_class="row",
            ),
            # Div(
            #     Field("image", wrapper_class="col-md-12"),
            #     css_class="row",
            # ),
            css_class="col",
            )
        )

class PreListForm(ModelForm):
    helper = PreListFormHelper()

    security = ModelChoiceField(
        queryset=Security.objects.all().exclude(
            trading_status__status=SecurityTradingStatus.TRADING_STATUS.de_listed
        ),
        widget=autocomplete.ModelSelect2(
            attrs={"data-placeholder": _("Security name or symbol")}
        ),
    )

    def clean(self):
        quantity = self.cleaned_data['quantity']
        listing_date = self.cleaned_data['listing_date']
        if quantity < 1:
            raise ValidationError("The quantity must be greater or equal to 1")
        if listing_date < datetime.now().date():
            raise ValidationError("Pre-order listing date has passed. The date must be in the future")
        return super().clean()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['start'].help_text = 'Start of the prelist'
        self.fields['end'].help_text = 'End of prelist.'
        self.fields['start'].required = True
        self.fields['end'].required = True
        self.fields['listing_date'].required = True
        self.fields["security"].widget.url = reverse("prelist:autocomplete")

    class Meta:
        model = PreList
        fields = ["security", "quantity", "price", "investment_fee", "vat_fee", "description",
                  "listing_date", "image", "start", "end"]
        widgets = {
            "start": django.forms.TextInput(
                attrs={"type": "date"}
            ),
            "end": django.forms.TextInput(attrs={"type": "date"}),
            "listing_date": django.forms.TextInput(attrs={"type": "date"})
        }


class PreListCommitmentForm(ModelForm):
    account = ModelChoiceField(
        queryset=Account.objects.all(),
        widget=autocomplete.ModelSelect2(
            attrs={"data-placeholder": _("User first and last name ")}
        )
    )

    prelist = ModelChoiceField(
        queryset=PreList.objects.filter(active=True, end__gte=datetime.now().date()),
        widget=autocomplete.ModelSelect2(
            attrs={"data-placeholder": _("Security name or symbol")}
        )
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["prelist"].widget.url = reverse("prelist:prelist_autocomplete")
        self.fields["account"].widget.url = reverse("prelist:account_autocomplete")

    def clean(self):
        data = self.cleaned_data['account']
        prelist = self.cleaned_data['prelist']
        quantity = self.cleaned_data['quantity']
        payment_method = self.cleaned_data['payment_method']
        payment_status = self.cleaned_data['payment_status']
        account = Account.objects.get(id=data.id)
        bal = account.broker_available
        investment_fee = prelist.price * quantity * (prelist.investment_fee / 100)
        vat_fee = (prelist.vat_fee / 100) * investment_fee
        cost = (prelist.price * quantity) + investment_fee + vat_fee
        share_balance = prelist.get_balance
        if quantity < 1:
            raise ValidationError("The quantity must be greater or eaqual to 1")
        if prelist.end < datetime.now().date():
            raise ValidationError("Prelist end date has passed!")
        if quantity > share_balance:
            raise ValidationError(f"Only {share_balance} shares available for commitment")
        if payment_method == PreListCommitment.PAYMENT_METHOD_CHOICES.Balance:
            if cost > bal:
                raise ValidationError("Insufficient Funds!")

    class Meta:
        model = PreListCommitment
        fields = ["account", "prelist", "quantity", "payment_method", "payment_status"]
