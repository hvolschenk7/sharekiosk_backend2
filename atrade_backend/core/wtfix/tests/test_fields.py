from datetime import datetime

from atrade_backend.core.wtfix.fields import FIXBooleanField, FIXDateField


class TestFIXDateField:
    def test_get_prep_value(self):
        f = FIXDateField()

        now = datetime.utcnow()
        assert f.get_prep_value(now.strftime("%Y-%m-%d")) == now.date()  # Django format
        assert f.get_prep_value(now.strftime("%Y%m%d")) == now.date()  # FIX format


class TestFIXBooleanField:
    def test_get_prep_value(self):
        f = FIXBooleanField()

        assert f.get_prep_value("Y") is True
        assert f.get_prep_value("N") is False

        assert f.get_prep_value("True") is True
        assert f.get_prep_value("false") is False

        assert f.get_prep_value(True) is True
        assert f.get_prep_value(False) is False
