import pytest
from django.core.exceptions import ValidationError
from wtfix.message.fieldset import ListFieldSet

from atrade_backend.core.wtfix.tests.conftest import DummyFixModel


class TestFIXMessageMixin:
    def test_get_values_from_message(self):
        msg = ListFieldSet((1, "abc"))
        data = DummyFixModel.get_field_values_from_message(msg)

        assert "fix_char_field" in data
        assert data["fix_char_field"] == "abc"
        assert "char_field" not in data

    def test_get_values_from_message_wrong_type_raises_exception(self):
        with pytest.raises(ValueError):
            msg = ListFieldSet((1, "abc"), (2, "xyz"))
            DummyFixModel.get_field_values_from_message(msg)

    def test_get_values_from_message_missing_required_raises_exception(self):
        with pytest.raises(ValidationError):
            msg = ListFieldSet()
            DummyFixModel.get_field_values_from_message(msg)
