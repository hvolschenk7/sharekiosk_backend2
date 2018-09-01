import pytest
from django.core.management import call_command

from ..models import ClientGroup, IdentifierType
from .factories import (
    BankFactory,
    BankAccountFactory,
    ResidentialAddressFactory,
    PostalAddressFactory,
    IndividualFactory,
    IndividualClientFactory,
    OrganizationFactory,
    NextOfKinFactory,
    ContactFactory,
    OrganizationClientFactory,
    ClientGroupFactory,
    IdentifierTypeFactory)

@pytest.fixture(scope="session")
def django_db_setup(django_db_setup, django_db_blocker):
    with django_db_blocker.unblock():

        # Populate test database with basic initial configuration
        call_command("loaddata", "identifier_type.json")
        call_command("loaddata", "juristic_person_type.json")
        call_command("loaddata", "client_group.json")
        call_command("loaddata", "document_type.json")
        call_command("loaddata", "bank.json")


@pytest.fixture
def zanibal_individual_data_sample():
    return {
        "accountOpened": 1510790400000,
        "active": True,
        "allowDebit Balance": False,
        "birthDate": 227404800000,
        "businessOfficeName": "0000000001",
        "cashAcct": "0000015051",
        "cashAcctBalance": "ZAR 0.00",
        "cellPhone": "+27831234567",
        "channel": "OFFICE",
        "countryOfDomicile": "ZA",
        "criminalConviction": False,
        "customerGroupName": "R",
        "customerType": "REGULAR",
        "dWTExemptCd": "0",
        "dWTOverridePerc": 20,
        "ecrmId": 23401,
        "emailAddress1": "john.doe@nowhere.com",
        "enrollInContribScheme": False,
        "ficaCompliant": "Y",
        "firstName": "John",
        "forcePasswordReset": False,
        "homePhone": "+27123456789",
        "iWTExemptCd": "0",
        "iWTOverridePerc": 0,
        "id": 1264885,
        "identifier": "7703175014085",
        "identifierType": "I",
        "label": "JOHN D DOE",
        "lastName": "Doe",
        "middleName": "",
        "moneyLaunderingRisk": False,
        "motherMaidenName": "Kruger",
        "name": "0000012526",
        "nationality": "ZA",
        "nexofKin": "Jane Doe",
        "nexofKinEmailAddress": "jane.doe@nowhere.com",
        "nextofKinAddress": "Some City",
        "nextofKinPhone": "0827851916",
        "nextofKinRelationship": "Wife",
        "partnerType": "INDIVIDUAL",
        "picture": "/9j/4AAQSkZJRgABAQEBLAEs…Bj3/nTjTlKSuilKKR//2Q==",
        "pictureFileName": "John Doe.jpg",
        "pictureMimeType": "John Doe.jpg",
        "politicallyExposed": False,
        "portalPassword": "1234pass!",
        "portalPasswordToken": "/1E0oMO/c2+2LXoJiVPLMQ==",
        "portalUserName": "jdoe",
        "primaryAddress1": "123 Some Street\r\nSome City",
        "primaryAddress2": "Some City",
        "primaryCity": "Pretoria",
        "primaryCountry": "ZA",
        "primaryPostCode": "0081",
        "primaryState": "Gauteng",
        "residentStatus": "N",
        "secretAnswer": "Ford",
        "secretQuestion": "What is the make of your first car?",
        "setttlementBankAccountName": "Mr John Doe",
        "setttlementBankAccountNumber": "12345678900",
        "setttlementBankAccountSCode": "824",
        "setttlementBankBranch": "Sandton",
        "setttlementBankName": "FNB",
        "taxIdNumber": "1234",
        "termsAndCondAccepted": False,
        "title": "§",
    }


@pytest.fixture
def individual_client_form_data():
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
        "client_group": ClientGroup.objects.get(name="Regular").id,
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
            "country_of_domicile": "ZA",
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
            },
            "postal_address": {
                "line_1": "P.O. Box 123",
                "city": "Pretoria",
                "province": "Gauteng",
                "post_code": "0081",
            },
            "identifier": "7703175014085",
            "identifier_type": IdentifierType.objects.get(type="Identity document").id,
            "date_of_birth": "1977-03-17",
            "nationality": "ZA",
        },
        "next_of_kin": {
            "name": "Jane Doe",
            "email": "jane.doe@nowhere.com",
            "address": "Some City",
            "phone": "+27821234567",
            "relationship": "Wife",
        },
    }


@pytest.fixture
def proto_client_individual():
    proto_bank = BankFactory.create()
    proto_bank_account = BankAccountFactory.create(bank_name=proto_bank)
    proto_residential_address = ResidentialAddressFactory.create()
    proto_postal_address = PostalAddressFactory.create()
    proto_next_of_kin = NextOfKinFactory.create()
    proto_contact = ContactFactory.create(next_of_kin=proto_next_of_kin)
    proto_client_group = ClientGroupFactory.create()
    proto_identifier = IdentifierTypeFactory.create()

    proto_individual = IndividualFactory.create(
        bank_account=proto_bank_account,
        residential_address=proto_residential_address,
        postal_address=proto_postal_address,
        contact=proto_contact,
        identifier_type=proto_identifier,
    )

    proto_client = IndividualClientFactory.build(
        juristic_person_individual=proto_individual,
        client_group=proto_client_group,
    )

    proto_client.juristic_person_individual.contact.next_of_kin.save()
    proto_client.juristic_person_individual.contact.save()
    proto_client.juristic_person_individual.save()

    return proto_client


@pytest.fixture
def proto_client_organization():
    proto_bank = BankFactory.create()
    proto_bank_account = BankAccountFactory.create(bank_name=proto_bank)
    proto_residential_address = ResidentialAddressFactory.create()
    proto_postal_address = PostalAddressFactory.create()
    proto_next_of_kin = NextOfKinFactory.create()
    proto_contact = ContactFactory.create(next_of_kin=proto_next_of_kin)
    proto_client_group = ClientGroupFactory.create()

    proto_organization = OrganizationFactory.create(
        bank_account=proto_bank_account,
        residential_address=proto_residential_address,
        postal_address=proto_postal_address,
        contact=proto_contact,
    )

    proto_client = OrganizationClientFactory.build(
        juristic_person_organization=proto_organization,
        client_group=proto_client_group,
    )

    proto_client.juristic_person_organization.save()

    return proto_client


@pytest.fixture
def valid_phone_numbers():
    return [
        ("0831234567", "+27 83 123 4567"),
        ("(012)1234567", "+27 12 123 4567"),
        ("+1 555 1234567", "+1 555-123-4567"),
        ("", "")
    ]
