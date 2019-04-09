from wtfix.core import utils
from wtfix.message.collections import FieldList
from wtfix.protocol.common import MsgType

from atrade_backend.core.wtfix.tests.conftest import DummyFixModel


class TestFIXMessageMixin:
    def test_get_field_defaults_from_fieldmap(self):
        msg = FieldList((1, "abc"))
        data = DummyFixModel.get_field_defaults_from_fieldmap(msg)

        assert "fix_char_field" in data
        assert data["fix_char_field"] == "abc"
        assert "char_field" not in data

    def test_get_field_defaults_from_fieldmap_null_value(self):
        msg = FieldList((1, "abc"), (3, utils.null))
        data = DummyFixModel.get_field_defaults_from_fieldmap(msg)

        assert "fix_int_field" in data
        assert data["fix_int_field"] is None

    def test_generate_fix_message(self):
        model = DummyFixModel(
            char_field="abc",
            fix_char_field="xyz",
            fix_bool_field=True,
            fix_int_field=123,
        )

        msg = model.generate_fix_message(MsgType.UserNotification)

        assert msg.type == MsgType.UserNotification
        assert str(msg[1]) == "xyz"
        assert bool(msg[2]) == True
        assert int(msg[3]) == 123

    def test_generate_fix_message_extra_fields(self):
        model = DummyFixModel(
            char_field="abc",
            fix_char_field="xyz",
            fix_bool_field=True,
            fix_int_field=123,
        )

        msg = model.generate_fix_message(
            MsgType.UserNotification, (4, "test_4"), (5, "test_5")
        )

        assert str(msg[4]) == "test_4"
        assert str(msg[5]) == "test_5"
