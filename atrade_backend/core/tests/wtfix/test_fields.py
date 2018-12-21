import datetime

from atrade_backend.core.wtfix import fields


class TestFIXField:
    def test_str(self):
        f = fields.FIXCharField(
            verbose_name="test name",
            name="test",
            tag=1
        )

        assert str(f).endswith("FIXCharField: test (1)>")

    def test_repr(self):
        f = fields.FIXCharField(
            verbose_name="test name",
            name="test",
            tag=1
        )

        assert repr(f).endswith("FIXCharField: test (1)>")


class TestFIXDateField:
    def test_get_prep_value(self):
        f = fields.FIXDateField()
        assert f.get_prep_value("20180101") == datetime.date(2018, 1, 1)
