from django.core.exceptions import ValidationError

import pytest

from sharekiosk_backend.core.validators import isalnum, isdigit


def test_isdigit_success():
    assert isdigit("123") is None


def test_isdigit_error():
    with pytest.raises(ValidationError):
        isdigit("abc123")


def test_isalnum_success():
    assert isalnum("abc123") is None


def test_isalnum_error():
    with pytest.raises(ValidationError):
        isalnum("abc.123")
