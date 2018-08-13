import logging

import pytest

from ...logging.utils import LogRecordUtils


@pytest.fixture
def log_records():
    events = []
    info_record = logging.makeLogRecord(
        {"msg": "Test info message", "level": logging.INFO}
    )

    error_record = logging.makeLogRecord(
        {"msg": "Test error message", "level": logging.ERROR}
    )
    events.append(info_record)
    events.append(error_record)

    return events


class TestLogRecordUtils:
    def test_filter_by_empty(self):
        assert LogRecordUtils.filter([]) == []

    def test_filter_by_no_filter(self, log_records):
        assert LogRecordUtils.filter(log_records) == log_records

    def test_filter_by_level(self, log_records):
        assert LogRecordUtils.filter(log_records, level=logging.INFO) == [
            log_records[0]
        ]

    def test_filter_by_level_not_found(self, log_records):
        assert LogRecordUtils.filter(log_records, level=logging.WARNING) == []

    def test_filter_by_msg(self, log_records):
        assert LogRecordUtils.filter(log_records, msg="Test error message") == [
            log_records[1]
        ]

    def test_enumerate_by(self, log_records):
        enumerated_events = LogRecordUtils.enumerate_by(log_records, ["level"])

        assert enumerated_events[logging.INFO] == 1
        assert enumerated_events[logging.ERROR] == 1

    def test_enumerate_by_invalid_type(self, log_records):
        with pytest.raises(TypeError):
            LogRecordUtils.enumerate_by(log_records, "level")
