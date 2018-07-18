import pytest
from django.test import TestCase

from atrade_backend.clients.utils import ProcessLog, SyncStatisticsCollector


class TestClientUtils(TestCase):
    def test_increment(self):

        stats = SyncStatisticsCollector()
        stats["test"] = 5

        stats.increment("test")
        assert stats["test"] == 6

    def test_increment_key_does_not_exist(self):

        stats = SyncStatisticsCollector()
        stats.increment("test")

        assert len(stats) == 1
        assert stats["test"] == 1

        stats.increment("test")
        assert len(stats) == 1
        assert stats["test"] == 2


class TestClientProcessLog(TestCase):
    def test_append_message(self):

        log = ProcessLog()
        log.append_message(ProcessLog.INFO, "Test message")

    def test_append_message_invalid_level(self):
        with pytest.raises(KeyError):

            log = ProcessLog()
            log.append_message("invalid", "Test message")

    def test_append_invalid_type(self):
        with pytest.raises(ValueError):
            log = ProcessLog()
            log.append("Test message")

    def test_append_invalid_level(self):
        with pytest.raises(KeyError):
            log = ProcessLog()
            log.append(("invalid", "Test message"))

