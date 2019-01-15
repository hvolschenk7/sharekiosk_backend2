from django.core.exceptions import ValidationError

from django.utils.translation import ugettext_lazy as _


def isdigit(value):
    if not value.isdigit():
        raise ValidationError(
            _("%(value)s should contain digits only."),
            code="invalid_digit",
            params={"value": value},
        )


def isalnum(value):
    if not value.isalnum():
        raise ValidationError(
            _("%(value)s should contain alphanumeric characters only."),
            code="invalid_alphanumeric",
            params={"value": value},
        )
