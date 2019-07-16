from datetime import datetime

from sharekiosk_backend.core.wtfix.fields import FIXBooleanField, FIXDateField


class TestFIXDateField:
    def test_to_python(self):
        f = FIXDateField()

        now = datetime.utcnow()
        assert f.to_python(now.strftime("%Y-%m-%d")) == now.date()  # Django format
        assert f.to_python(now.strftime("%Y%m%d")) == now.date()  # FIX format


class TestFIXBooleanField:
    def test_to_python(self):
        f = FIXBooleanField()

        assert f.to_python("Y") is True
        assert f.to_python("N") is False

        assert f.to_python("True") is True
        assert f.to_python("false") is False

        assert f.to_python(True) is True
        assert f.to_python(False) is False
