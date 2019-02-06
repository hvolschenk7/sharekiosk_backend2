import pytest
from django.utils import timezone

from ...clients.models import Client, DocumentType
from ...clients.tests.factories import (
    IndividualClientFactory,
    CompanyClientFactory,
    TrustClientFactory,
    DocumentTypeFactory,
    IndividualFactory,
)


class TestClientQueryset:
    def test_fica_compliant(self):

        fica_approved = IndividualClientFactory.create()
        fica_approved.juristic_person.fica_compliant = True
        fica_approved.juristic_person.save()

        CompanyClientFactory.create()
        TrustClientFactory.create()
        assert Client.objects.fica_compliant().count() == 1

    def test_not_fica_compliant(self):

        IndividualClientFactory.create_batch(3)
        CompanyClientFactory.create()
        TrustClientFactory.create()
        assert Client.objects.not_fica_compliant().count() == 5


class TestDocumentTypeQueryset:
    def test_apply_filter_string_no_filter(self):
        DocumentTypeFactory.create_batch(3, juristic_person_type="", required=False)
        individual = IndividualFactory.build()
        assert len(DocumentType.objects.get_document_types(individual)) == 3

    def test_apply_filter_string_not_none_no_match(self):
        doc_types = DocumentTypeFactory.create_batch(
            3, juristic_person_type="", required=False
        )
        individual = IndividualFactory.build()

        doc_types[0].filter_string = "date_of_death"
        doc_types[0].save()
        assert len(DocumentType.objects.get_document_types(individual)) == 2

    def test_apply_filter_string_not_none_match(self):
        doc_types = DocumentTypeFactory.create_batch(
            3, juristic_person_type="", required=False
        )
        individual = IndividualFactory.build(date_of_death=timezone.now())

        doc_types[0].filter_string = "date_of_death"
        doc_types[0].save()
        assert len(DocumentType.objects.get_document_types(individual)) == 3

    def test_apply_filter_string_value_no_match(self):
        doc_types = DocumentTypeFactory.create_batch(
            3, juristic_person_type="", required=False
        )
        individual = IndividualFactory.build(nationality="GB")

        doc_types[0].filter_string = "nationality=ZA"
        doc_types[0].save()
        assert len(DocumentType.objects.get_document_types(individual)) == 2

    def test_apply_filter_string_value_match(self):
        doc_types = DocumentTypeFactory.create_batch(
            3, juristic_person_type="", required=False
        )
        individual = IndividualFactory.build(nationality="ZA")

        doc_types[0].filter_string = "nationality=ZA"
        doc_types[0].save()
        assert len(DocumentType.objects.get_document_types(individual)) == 3

    def test_apply_filter_string_value_multiple_match(self):
        doc_types = DocumentTypeFactory.create_batch(
            3, juristic_person_type="", required=False
        )
        individual = IndividualFactory.build(
            date_of_death=timezone.now(), nationality="ZA"
        )

        doc_types[0].filter_string = "date_of_death,nationality=ZA"
        doc_types[0].save()
        assert len(DocumentType.objects.get_document_types(individual)) == 3

    def test_apply_filter_string_value_multiple_match2(self):
        with pytest.raises(ValueError):
            doc_types = DocumentTypeFactory.create_batch(
                3, juristic_person_type="", required=False
            )
            individual = IndividualFactory.build(
                date_of_death=timezone.now(), nationality="ZA"
            )

            doc_types[0].filter_string = "nationality=ZA=parse_error, date_of_death"
            doc_types[0].save()
            DocumentType.objects.get_document_types(individual)
