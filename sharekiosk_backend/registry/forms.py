from django import forms

from .models import Account

class AccountForm(forms.ModelForm):
    class Meta:
        model = Account
        fields = '__all__'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Ensure account has client name display on the django admin
        self.fields['client'].label_from_instance = lambda obj: obj.get_display_name
