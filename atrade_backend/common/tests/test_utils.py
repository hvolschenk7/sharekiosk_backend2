
import pytest

from ..utils import EventLog


@pytest.fixture
def event_log():
    event_log = EventLog()
    event_log.log(EventLog.INFO, "Info event", test_key="test_value 1")
    event_log.log(EventLog.WARNING, "Warning event", test_key="test_value 2")

    return event_log


class TestEventLog:
    def test_append(self, event_log):
        event_log = EventLog()
        event_log.append(
            {EventLog.LEVEL_KEY: EventLog.INFO, EventLog.EVENT_KEY: "Test event"}
        )

        assert event_log == [
            {EventLog.LEVEL_KEY: EventLog.INFO, EventLog.EVENT_KEY: "Test event"}
        ]

    def test_append_not_dict(self, event_log):
        with pytest.raises(TypeError):
            event_log.append("invalid_type")

    def test_append_missing_key(self, event_log):
        with pytest.raises(TypeError):
            event_log.append({EventLog.EVENT_KEY: "Test event"})

    def test_cannot_insert(self, event_log):
        with pytest.raises(NotImplementedError):
            event_log.insert(0, {EventLog.EVENT_KEY: "Test event"})

    def test_log(self, event_log):
        event_log = EventLog()
        event_log.log(EventLog.INFO, "Test event")

        assert event_log == [
            {EventLog.LEVEL_KEY: EventLog.INFO, EventLog.EVENT_KEY: "Test event"}
        ]

    def test_log_invalid_level(self, event_log):
        with pytest.raises(KeyError):
            event_log.log("invalid", "Test event")

    def test_filter_by_empty(self, event_log):
        event_log = EventLog()
        assert event_log.filter_by() == []

    def test_filter_by_no_filter(self, event_log):
        assert event_log.filter_by() == event_log

    def test_filter_by_level(self, event_log):
        assert event_log.filter_by(level=EventLog.INFO)[0] == event_log[0]

    def test_filter_by_level_not_found(self, event_log):
        assert event_log.filter_by(level=EventLog.ERROR) == []

    def test_filter_by_event(self, event_log):
        assert event_log.filter_by(event="Info event")[0] == event_log[0]

    def test_filter_by_invalid_level(self, event_log):
        with pytest.raises(KeyError):
            event_log.filter_by("invalid_level")

    def test_filter_by_key(self, event_log):
        assert event_log.filter_by(test_key="test_value 1")[0] == event_log[0]

    def test_enumerate_by(self, event_log):
        event_log.log(EventLog.WARNING, "Warning event 2")

        enumerated_events = event_log.enumerate_by([EventLog.LEVEL_KEY])
        assert enumerated_events[EventLog.INFO] == 1
        assert enumerated_events[EventLog.WARNING] == 2

        enumerated_events = event_log.enumerate_by([EventLog.LEVEL_KEY, "test_key"])
        assert enumerated_events["test_value 1"] == 1

    def test_enumerate_by_invalid_type(self, event_log):
        with pytest.raises(TypeError):
            event_log.enumerate_by(EventLog.LEVEL_KEY)
