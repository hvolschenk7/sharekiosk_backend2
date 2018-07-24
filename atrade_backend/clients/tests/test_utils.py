
import pytest
from django.test import TestCase

from ...clients.utils import EventLog


class TestEventLog(TestCase):
    def setUp(self):
        self.event_log = EventLog()
        self.event_log.log(EventLog.INFO, "Info event", test_key="test_value 1")
        self.event_log.log(EventLog.WARNING, "Warning event", test_key="test_value 2")

    def test_append(self):
        event_log = EventLog()
        event_log.append(
            {EventLog.LEVEL_KEY: EventLog.INFO, EventLog.EVENT_KEY: "Test event"}
        )

        self.assertEqual(
            event_log,
            [{EventLog.LEVEL_KEY: EventLog.INFO, EventLog.EVENT_KEY: "Test event"}],
        )

    def test_append_not_dict(self):
        with pytest.raises(TypeError):
            self.event_log.append("invalid_type")

    def test_append_missing_key(self):
        with pytest.raises(TypeError):
            self.event_log.append({EventLog.EVENT_KEY: "Test event"})

    def test_cannot_insert(self):
        with pytest.raises(NotImplementedError):
            self.event_log.insert(0, {EventLog.EVENT_KEY: "Test event"})

    def test_log(self):
        event_log = EventLog()
        event_log.log(EventLog.INFO, "Test event")

        self.assertEqual(
            event_log,
            [{EventLog.LEVEL_KEY: EventLog.INFO, EventLog.EVENT_KEY: "Test event"}],
        )

    def test_log_invalid_level(self):
        with pytest.raises(KeyError):
            self.event_log.log("invalid", "Test event")

    def test_filter_by_empty(self):
        event_log = EventLog()
        self.assertEqual(event_log.filter_by(), [])

    def test_filter_by_no_filter(self):
        self.assertEqual(self.event_log.filter_by(), self.event_log)

    def test_filter_by_level(self):
        self.assertEqual(
            self.event_log.filter_by(level=EventLog.INFO)[0], self.event_log[0]
        )

    def test_filter_by_level_not_found(self):
        self.assertEqual(self.event_log.filter_by(level=EventLog.ERROR), [])

    def test_filter_by_event(self):
        self.assertEqual(
            self.event_log.filter_by(event="Info event")[0], self.event_log[0]
        )

    def test_filter_by_invalid_level(self):
        with pytest.raises(KeyError):
            self.event_log.filter_by("invalid_level")

    def test_filter_by_key(self):
        self.assertEqual(
            self.event_log.filter_by(test_key="test_value 1")[0], self.event_log[0]
        )

    def test_enumerate_by(self):
        self.event_log.log(EventLog.WARNING, "Warning event 2")

        enumerated_events = self.event_log.enumerate_by([EventLog.LEVEL_KEY])
        self.assertEqual(enumerated_events[EventLog.INFO], 1)
        self.assertEqual(enumerated_events[EventLog.WARNING], 2)

        enumerated_events = self.event_log.enumerate_by(
            [EventLog.LEVEL_KEY, "test_key"]
        )
        self.assertEqual(enumerated_events["test_value 1"], 1)

    def test_enumerate_by_invalid_type(self):
        with pytest.raises(TypeError):
            self.event_log.enumerate_by(EventLog.LEVEL_KEY)
