from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from atrade_backend.zanibal.models import ZanibalAgentReport, ZanibalClientID


class TestZanibalAgentReportModel(TestCase):
    def test_string_representation(self):

        report = ZanibalAgentReport(
            file=SimpleUploadedFile("test_file.csv", "file contents".encode()),
            notes="test notes",
        )
        self.assertEqual(str(report), "test_file.csv (test notes)")


class TestZanibalClientIDModel(TestCase):
    def test_string_representation(self):

        client = ZanibalClientID(zanibal_id="123", label="test label")
        self.assertEqual(str(client), "123 (test label)")
