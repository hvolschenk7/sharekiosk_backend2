from factory import DjangoModelFactory, Faker, SubFactory

from ...clients.models import Client, Contact, Individual, Organization


sample_individual_data = {
    "accountOpened": 1510790400000,
    "active": True,
    "allowDebit Balance": False,
    "birthDate": 227404800000,
    "businessOfficeName": "0000000001",
    "cashAcct": "0000015051",
    "cashAcctBalance": "ZAR 0.00",
    "cellPhone": "+27834477899",
    "channel": "OFFICE",
    "countryOfDomicile": "ZA",
    "criminalConviction": False,
    "customerGroupName": "R",
    "customerType": "REGULAR",
    "dWTExemptCd": "0",
    "dWTOverridePerc": 0,
    "ecrmId": 23401,
    "emailAddress1": "john.cass77@gmail.com",
    "enrollInContribScheme": False,
    "ficaCompliant": "Y",
    "firstName": "John",
    "forcePasswordReset": False,
    "homePhone": "0128051234",
    "iWTExemptCd": "0",
    "iWTOverridePerc": 0,
    "id": 1264885,
    "identifier": "7703175014085",
    "identifierType": "I",
    "label": "JOHN ANDRIES CASS",
    "lastName": "Cass",
    "middleName": "Andries",
    "moneyLaunderingRisk": False,
    "motherMaidenName": "Kruger",
    "name": "0000012526",
    "nationality": "ZA",
    "nexofKin": "Nicolize Cass",
    "nexofKinEmailAddress": "nicolize.cass@gmail.com",
    "nextofKinAddress": "Willow Acres Estate",
    "nextofKinPhone": "0827851916",
    "nextofKinRelationship": "Wife",
    "partnerType": "INDIVIDUAL",
    "picture": "/9j/4AAQSkZJRgABAQEBLAEs…Bj3/nTjTlKSuilKKR//2Q==",
    "pictureFileName": "John Cass.jpg",
    "pictureMimeType": "John Cass.jpg",
    "politicallyExposed": False,
    "portalPassword": "@Tr@d3!!",
    "portalPasswordToken": "/1E0oMO/c2+2LXoJiVPLMQ==",
    "portalUserName": "jcass77",
    "primaryAddress1": "3 Hadeda Crescent\r\nWillow Acres Estate",
    "primaryAddress2": "Willow Acres Estate",
    "primaryCity": "Pretoria",
    "primaryCountry": "ZA",
    "primaryPostCode": "0081",
    "primaryState": "Gauteng",
    "residentStatus": "N",
    "secretAnswer": "Ford",
    "secretQuestion": "What is the make of your first car?",
    "setttlementBankAccountName": "tersia@atrade.co.za",
    "setttlementBankAccountNumber": "62140400962",
    "setttlementBankAccountSCode": "824",
    "setttlementBankBranch": "Sandton",
    "setttlementBankName": "RMB",
    "taxIdNumber": "1234",
    "termsAndCondAccepted": False,
    "title": "Mr",
}


class ContactFactory(DjangoModelFactory):
    first_name = Faker("first_name")
    last_name = Faker("last_name")

    class Meta:
        model = Contact


class IndividualFactory(DjangoModelFactory):
    contact = SubFactory(ContactFactory)

    class Meta:
        model = Individual


class OrganizationFactory(DjangoModelFactory):
    company_name = Faker("company")
    contact = SubFactory(ContactFactory)

    class Meta:
        model = Organization


class ClientFactory(DjangoModelFactory):

    juristic_person_individual = SubFactory(IndividualFactory)

    class Meta:
        model = Client
