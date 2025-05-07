from django import forms

from .models import Encumbrance

class EncumbranceForm(forms.ModelForm):
    class Meta:
        model = Encumbrance
        fields = '__all__'

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Ensure encumbrances has client name display on the django admin
        self.fields['account'].label_from_instance = lambda obj: obj.get_display_name
