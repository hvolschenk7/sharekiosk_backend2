from django.core.exceptions import ValidationError

from django.utils.translation import ugettext_lazy as _


def isdigit(value):
    if not value.isdigit():
        raise ValidationError(_(f"{value} should contain digits only."))


def isalnum(value):
    if not value.isalnum():
        raise ValidationError(
            _(f"{value} should contain alphanumeric characters only.")
        )
