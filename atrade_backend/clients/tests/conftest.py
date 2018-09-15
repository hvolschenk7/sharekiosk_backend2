import pytest
from django.contrib.contenttypes.models import ContentType
from django.core.management import call_command
from selenium import webdriver

from atrade_backend.clients.models import ClientGroup, IdentifierType, Document, Individual, DocumentType
from .factories import IndividualClientFactory, CompanyClientFactory, DocumentTypeFactory, DocumentFactory

from faker import Faker


fake = Faker()


@pytest.fixture
def django_db_setup(django_db_setup, django_db_blocker):
    with django_db_blocker.unblock():

        # Populate test database with basic initial configuration
        call_command("loaddata", "identifier_type.json")
        call_command("loaddata", "client_group.json")
        call_command("loaddata", "bank.json")


@pytest.fixture
def logged_in_user(client, django_user_model):
    username = fake.name()
    password = fake.word()
    user = django_user_model.objects.create_user(username=username, password=password)
    client.login(username=username, password=password)

    return user


@pytest.fixture(scope="module")
def browser(request):
    """Provide a selenium webdriver instance."""
    # SetUp
    options = webdriver.FirefoxOptions()
    options.headless = True

    browser = webdriver.Firefox(firefox_options=options)

    yield browser

    # TearDown
    browser.quit()


@pytest.fixture
def authenticated_browser(browser, client, live_server, logged_in_user):
    """
    Return a browser instance with logged-in user session.

    see: https://flowfx.de/blog/test-django-with-selenium-pytest-and-user-authentication/

    """

    cookie = client.cookies["sessionid"]

    browser.get(live_server.url)
    browser.add_cookie(
        {"name": "sessionid", "value": cookie.value, "secure": False, "path": "/"}
    )
    browser.refresh()

    return browser


@pytest.fixture
def admin_browser(browser, client, live_server, admin_user):
    client.force_login(admin_user)
    cookie = client.cookies["sessionid"]

    browser.get(live_server.url)
    browser.add_cookie(
        {"name": "sessionid", "value": cookie.value, "secure": False, "path": "/"}
    )
    browser.refresh()

    return browser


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
def zanibal_organization_data_sample():
    return {
        "accountOpened": 1528412400000,
        "active": True,
        "allowDebitBalance": False,
        "birthDate": 1297638000000,
        "businessOfficeName": "0000000001",
        "cashAcct": "0000021921",
        "cashAcctBalance": "ZAR 2,000,000.50",
        "cellPhone": "+19123456789",
        "channel": "OFFICE",
        "countryOfDomicile": "US",
        "criminalConviction": False,
        "customerGroupName": "I",
        "customerType": "REGULAR",
        "dWTExemptCd": "0",
        "dWTOverridePerc": 20,
        "ecrmId": 32804,
        "emailAddress1": "jane.doe@nowhere.com",
        "enrollInContribScheme": False,
        "ficaCompliant": "Y",
        "firstName": "",
        "forcePasswordReset": False,
        "iWTExemptCd": "0",
        "iWTOverridePerc": 0,
        "id": 1345594,
        "identifier": "27-1234567",
        "identifierType": "I",
        "label": "ACME FUND, LP",
        "lastName": "Acme Fund, LP",
        "middleName": "",
        "moneyLaunderingRisk": False,
        "name": "0000017982",
        "nationality": "US",
        "nexofKin": "Jane Doe",
        "partnerType": "ORGANIZATION",
        "portalPassword": "1234pass!",
        "portalPasswordToken": "Jht6akCosehqK5MZTKLuRQ==",
        "portalUserName": "1382676",
        "primaryAddress1": "123 W 12th Street, 33L",
        "primaryAddress2": "",
        "primaryCity": "New York",
        "primaryCountry": "US",
        "primaryPostCode": "10016",
        "primaryState": "Other",
        "residentStatus": "N",
        "secondaryAddress1": "123 W 12th Street, 33L",
        "secondaryCity": "New York",
        "secondaryCountry": "US",
        "secondaryPostCode": "10016",
        "secondaryState": "Other",
        "secretAnswer": "Queens",
        "secretQuestion": "What city were you born in?",
        "setttlementBankAccountName": "Acme Fund, LP",
        "setttlementBankAccountNumber": "80001884353",
        "setttlementBankBranch": "San Francisco",
        "setttlementBankName": "OTHERS BANKS",
        "taxIdNumber": "27-1234567",
        "termsAndCondAccepted": True,
        "title": "",
    }


@pytest.fixture
def individual_client_form_data():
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
def valid_phone_numbers():
    return [
        ("0831234567", "+27 83 123 4567"),
        ("(012)1234567", "+27 12 123 4567"),
        ("+1 555 1234567", "+1 555-123-4567"),
        ("", ""),
    ]


@pytest.fixture
def individual_client_with_docs():
    proto_client_individual = IndividualClientFactory.create()
    # Create three new doc types for 'individual' type models
    doc_types = {"Identity document": Document.STATUS_CHOICES.N, "Tax number": Document.STATUS_CHOICES.V,
                 "Bank account": Document.STATUS_CHOICES.P}

    docs = []
    for doc_type, doc_status in doc_types.items():
        proto_doc_type = DocumentTypeFactory.create(
            type=doc_type
        )
        if doc_type != "Bank account":
            # Keep 'bank account' as a generic type that can be linked to any model type.
            proto_doc_type.juristic_person_type.set([ContentType.objects.get_for_model(Individual)])

            docs.append(
                DocumentFactory(
                    type=DocumentType.objects.get(id=proto_doc_type.id),
                    juristic_person_individual=Individual.objects.get(
                        identifier=proto_client_individual.juristic_person.identifier),
                    status=doc_status
                )
            )

    return proto_client_individual
