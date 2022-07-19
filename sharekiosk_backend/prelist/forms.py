from datetime import datetime

import django
from django.core.exceptions import ValidationError
from django.forms import ModelForm, ModelChoiceField

from sharekiosk_backend.prelist.models import PreList, PreListCommitment
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, Field, Div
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

    def clean(self):
        quantity = self.cleaned_data['quantity']
        if quantity < 1:
            raise ValidationError("The quantity must be greater or eaqual to 1")
        return super().clean()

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

    prelist = ModelChoiceField(
        queryset=PreList.objects.filter(active=True, end__gte=datetime.now().date())
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

    def clean(self):
        data = self.cleaned_data['account']
        prelist = self.cleaned_data['prelist']
        quantity = self.cleaned_data['quantity']
        account = Account.objects.get(id=data.id)
        bal = account.broker_available
        cost = prelist.price * quantity
        share_balance = prelist.get_balance
        if quantity < 1:
            raise ValidationError("The quantity must be greater or eaqual to 1")
        if prelist.end < datetime.now().date():
            raise ValidationError("Prelist end date has passed!")
        if quantity > share_balance:
            raise ValidationError(f"Only {share_balance} shares available for commitment")
        if cost > bal:
            raise ValidationError("Insufficient Funds!")

    class Meta:
        model = PreListCommitment
        fields = ["account", "prelist", "quantity"]
