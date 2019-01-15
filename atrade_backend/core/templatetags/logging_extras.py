from logging import LogRecord

from django import template
from django.core.exceptions import ValidationError
from django.utils.translation import ugettext_lazy as _

register = template.Library()

PRIMARY = "primary"
SECONDARY = "secondary"
SUCCESS = "success"
DANGER = "danger"
WARNING = "warning"
INFO = "info"
LIGHT = "light"
DARK = "dark"
MUTED = "muted"
WHITE = "white"

COLORS = {
    PRIMARY: PRIMARY,
    SECONDARY: SECONDARY,
    SUCCESS: SUCCESS,
    DANGER: DANGER,
    WARNING: WARNING,
    INFO: INFO,
    LIGHT: LIGHT,
    DARK: DARK,
    MUTED: MUTED,
    WHITE: WHITE,
}


def validate_color(color):
    if color not in COLORS:
        raise ValidationError(
            _("Invalid bootstrap color '%(color)s'"),
            code="invalid_color",
            params={"color": color},
        )


@register.filter(name="bootstrap_color")
def get_bootstrap_color(value: LogRecord):
    color = vars(value).get("color", value.levelname).lower()

    if color == "error":  # Map errors to bootstrap's 'danger' color
        color = "danger"
    validate_color(color)
    return color
