import base64
from decimal import Decimal

import faker
import pytest
from django.contrib.contenttypes.models import ContentType

from atrade_backend.registry.models import Holdings
from atrade_backend.registry.tests.factories import HoldingsFactory
from ...clients.models import (
    ClientGroup,
    IdentifierType,
    Document,
    Individual,
    DocumentType,
)
from .factories import (
    IndividualClientFactory,
    CompanyClientFactory,
    DocumentTypeFactory,
    DocumentFactory,
    TrustClientFactory,
)


@pytest.fixture
def individual_client_form_data(db, django_db_blocker):
    with django_db_blocker.unblock():
        identifier_type = IdentifierType.objects.get(type="Identity document")
        client_group = ClientGroup.objects.get(name="Regular")
        return {
            "start": "2017-11-16",
            "channel": "E",
            "user": {
                "is_active": True,
                "email": "john.doe@nowhere.com",
                "username": "jdoe",
                "password": "1234pass!",
                "security_question": "What is the make of your first car?",
                "security_answer": "Ford",
                "force_password_reset": False,
            },
            "zanibal_id": "1264885",
            "zanibal_client_number": "0000012526",
            "client_group": client_group.id,
            "dwt_exemption_code": "",
            "dwt_percentage": "20",
            "terms_accepted": False,
            "juristic_person_individual": {
                "contact": {
                    "first_name": "John",
                    "middle_name": "",
                    "last_name": "Doe",
                    "cell_phone": "+27831234567",
                    "home_phone": "+27123456789",
                    "work_phone": "+27123456789",
                    "email_address": "john.doe@nowhere.com",
                },
                "tax_number": "1234",
                "resident_status": "N",
                "fica_compliant": True,
                "bank_account": {
                    "bank_name": {"name": "FNB"},
                    "account_holder": "Mr John Doe",
                    "account_number": 12345678900,
                    "branch_code": "0824",
                    "branch": "Sandton",
                },
                "residential_address": {
                    "line_1": "123 Some Street\r\nSome City",
                    "line_2": "Some City",
                    "city": "Pretoria",
                    "province": "Gauteng",
                    "post_code": "0081",
                    "country": "ZA",
                },
                "postal_address": {
                    "line_1": "P.O. Box 123",
                    "city": "Pretoria",
                    "province": "Gauteng",
                    "post_code": "0081",
                    "country": "ZA",
                },
                "identifier": "7703175014085",
                "identifier_type": identifier_type.id,
                "date_of_birth": "1977-03-17",
                "nationality": "ZA",
            },
            "alternate_contact": {
                "name": "Jane Doe",
                "email": "jane.doe@nowhere.com",
                "address": "Some City",
                "phone": "+27821234567",
                "relationship": "Wife",
            },
        }


@pytest.fixture
def proto_client_individual():
    return IndividualClientFactory.build()


@pytest.fixture
def proto_client_company():
    return CompanyClientFactory.build()


@pytest.fixture
def proto_client_trust():
    return TrustClientFactory.build()


@pytest.fixture
def proto_client_individual_with_holdings(db):
    # A client with holdings assigned
    client = IndividualClientFactory.create(
        account_id="12345",
        client_id="54321"
    )

    holdings = HoldingsFactory.create(
        account_id=client.account_id,
        client_id=client.client_id,
        available_cash=Decimal(50.00),
        locked_cash=Decimal(50.00),
        cash_balance=Decimal(100.00),
        symbol=Holdings.CASH_SYMBOL
    )

    return client


@pytest.fixture
def valid_phone_numbers():
    return [
        ("0831234567", "+27 83 123 4567"),
        ("(012)1234567", "+27 12 123 4567"),
        ("+18554196348", "+1 855-419-6348"),
        ("", ""),
    ]


@pytest.fixture
def individual_client_with_docs():
    proto_client_individual = IndividualClientFactory.create()
    # Create three new doc types for 'individual' type models
    doc_types = {
        "Identity document": Document.STATUS_CHOICES.N,
        "Tax number": Document.STATUS_CHOICES.V,
        "Bank account": Document.STATUS_CHOICES.P,
    }

    for doc_type, doc_status in doc_types.items():
        proto_doc_type = DocumentTypeFactory.create(
            type=doc_type, juristic_person_type="", required=True
        )
        if doc_type != "Bank account":
            # Keep 'bank account' as a generic type that can be linked to any model type.
            proto_doc_type.juristic_person_type.set(
                [ContentType.objects.get_for_model(Individual)]
            )

            # Attach ID and tax number document
            DocumentFactory.create(
                type=DocumentType.objects.get(id=proto_doc_type.id),
                juristic_person_individual=Individual.objects.get(
                    identifier=proto_client_individual.juristic_person.identifier
                ),
                status=doc_status,
            )

    return proto_client_individual


@pytest.fixture
def fica_document_data(db):
    return {
        "type": DocumentTypeFactory.create().type,
        "file_name": faker.Faker().file_name(),
        "file_content": str(base64.encodebytes(b"some random text")),
        "file_type": "text/plain",
        "status": "N",
    }
