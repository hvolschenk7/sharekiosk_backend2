from wtfix.core import utils
from wtfix.message.fieldset import ListFieldSet

from atrade_backend.core.wtfix.tests.conftest import DummyFixModel


class TestFIXMessageMixin:
    def test_get_field_defaults_from_fieldset(self):
        msg = ListFieldSet((1, "abc"))
        data = DummyFixModel.get_field_defaults_from_fieldset(msg)

        assert "fix_char_field" in data
        assert data["fix_char_field"] == "abc"
        assert "char_field" not in data

    def test_get_field_defaults_from_fieldset_null_value(self):
        msg = ListFieldSet((1, "abc"), (3, utils.null))
        data = DummyFixModel.get_field_defaults_from_fieldset(msg)

        assert "fix_int_field" in data
        assert data["fix_int_field"] is None
