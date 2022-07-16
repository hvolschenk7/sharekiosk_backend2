from dal import autocomplete
import django
from django.core.exceptions import ValidationError
from django.forms import (
    ModelForm,
    ModelChoiceField,
)
from django.urls import reverse
from django.utils.translation import ugettext_lazy as _
from sharekiosk_backend import prelist

from sharekiosk_backend.market.models import Security, SecurityTradingStatus
from sharekiosk_backend.prelist.models import PreList, PreListCommitment
from crispy_forms.helper import FormHelper

from crispy_forms.layout import Layout, Fieldset, Field, Div

from sharekiosk_backend.registry.models import Account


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
                Field("start", wrapper_class="col-md-6"),
                Field("end", wrapper_class="col-md-6"),
                css_class="row",
            ),
            css_class="col",
            )
        )

class PreListForm(ModelForm):
    helper = PreListFormHelper()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['start'].help_text = 'Start of the prelist'
        self.fields['end'].help_text = 'End of prelist.'
        self.fields['start'].required = True
        self.fields['end'].required = True

    class Meta:
        model = PreList
        fields = ["security", "quantity", "price", "start", "end"]
        widgets = {
            "start": django.forms.TextInput(
                attrs={"type": "date"}
            ),
            "end": django.forms.TextInput(attrs={"type": "date"})
        }


class PreListCommitmentForm(ModelForm):
    #helper = PreListFormHelper()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

    def clean(self):
        data = self.cleaned_data['account']
        prelist = self.cleaned_data['prelist']
        quantity = self.cleaned_data['quantity']
        account = Account.objects.get(id=data.id)
        bal = account.broker_available
        cost = prelist.price * quantity
        if cost > bal:
            raise ValidationError("Insufficient Funds!")

    class Meta:
        model = PreListCommitment
        fields = ["account", "prelist", "quantity"]
