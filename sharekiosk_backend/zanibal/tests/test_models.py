from django.core.files.uploadedfile import SimpleUploadedFile

from ..models import ZanibalClientReport, ZanibalClientID


class TestZanibalAgentReportModel:
    def test_string_representation(self):

        report = ZanibalClientReport(
            file=SimpleUploadedFile("test_file.csv", "file contents".encode()),
            notes="test notes",
        )
        assert str(report) == "test_file.csv (test notes)"


class TestZanibalClientIDModel:
    def test_string_representation(self):

        client = ZanibalClientID(zanibal_id="123", label="test label")
        assert str(client) == "123 (test label)"
