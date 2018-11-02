import logging
from datetime import datetime

import coreapi
import dramatiq
from django.conf import settings
from django.db import transaction

from atrade_backend.brokers.models import Broker
from atrade_backend.registry import utils
from atrade_backend.registry.models import Transaction
from ..registry.api.serializers import HoldingsSerializerV1, TransactionSerializerV1
from ..clients.models import Client
from ..registry.api import transports
from ..registry.api.documents import RegistryDocument
from ..core.models import ConnectionStatus

logger = logging.getLogger(__name__)


@dramatiq.actor(max_retries=0, time_limit=30000)
def check_registry_connection():
    """
    Check the status of the connection to the 4AX registry.

    Will update the relevant ConnectionStatus database entry.
    :return: The newly created or updated ConnectionStatus object for the registry system.
    """

    return ConnectionStatus.update_or_create(
        settings.REGISTRY_API_HOST, int(settings.REGISTRY_API_PORT)
    )


def _save_records(records, serializer_class):
    unique_clients = set()
    for entry in records:
        logger.info(f"Now saving record: {entry}.")
        serializer = serializer_class(data=entry)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        unique_clients.add(serializer.validated_data["account_id"])

    return len(unique_clients)


@dramatiq.actor(max_retries=0, time_limit=60000)
@transaction.non_atomic_requests
def pull_holdings(broker_id=None, account_ids=None):
    """
    Pull holdings from the 4AX registry using either the broker_id or specific list of client ids. If neither of these
    input parameters are provided then holdings will be pulled for all existing Client objects in the database.

    This function will create or update the relevant Holdings database entries.

    :param broker_id: The registry-assigned broker ID to retrieve holdings for.
    :param account_ids: A list of Client.account_ids to pull holdings for.
    :return: None.
    """
    if broker_id is None and (account_ids is None or len(account_ids) == 0):
        logger.warning(
            f"No broker ID or client IDs specified. Pulling holdings for all existing clients."
        )
        account_ids = Client.objects.values_list("account_id", flat=True)

    api_client = coreapi.Client(transports=[transports.RegistryHTTPTransport()])
    document = RegistryDocument()

    count = 0
    if account_ids is None or len(account_ids) == 0:
        logger.info(f"Pulling holdings for all '{broker_id}' client(s)...")
        holdings = api_client.action(
            document, ["GetHoldings"], params={"BrokerID": broker_id}
        )
        count = _save_records(holdings, HoldingsSerializerV1)
    else:
        logger.info(f"Pulling holdings for {len(account_ids)} client(s)...")
        for account_id in account_ids:
            holdings = api_client.action(
                document, ["GetHoldings"], params={"Account": account_id}
            )
            count += _save_records(holdings, HoldingsSerializerV1)

    logger.info(f"Successfully pulled holdings for {count} client(s)!")
    return count


@dramatiq.actor(max_retries=0, time_limit=60000)
@transaction.non_atomic_requests
def get_transactions(broker_id=None, exchange_id=None, account_ids=None):
    """
    Get transaction information from the 4AX registry using either the broker_id or specific list of client ids. If
    neither of these input parameters are provided then transactions will be retrieved for all existing Client objects
    in the database.

    This function will create or update the relevant Transaction database entries.

    :param broker_id: The registry-assigned broker ID to get transactions for.
    :param exchange_id: The exchange-assigned broker ID to get the transactions for.
    :param account_ids: A list of Client.account_ids to get transactions for.
    :return: None.
    """
    if broker_id is None and (account_ids is None or len(account_ids) == 0):
        logger.warning(
            f"No broker ID or client IDs specified. Getting transactions for all existing clients."
        )
        account_ids = Client.objects.values_list("account_id", flat=True)

    api_client = coreapi.Client(transports=[transports.RegistryHTTPTransport()])
    document = RegistryDocument()

    count = 0
    if account_ids is None or len(account_ids) == 0:
        logger.info(f"Getting transactions for all '{broker_id}' client(s)...")
        transactions = api_client.action(
            document,
            ["GetTransactions"],
            params={
                "BrokerID": exchange_id,
                "TransactionTypeID": Transaction.TYPE_CHOICES.inflow,
            },
        )
        count = _save_records(transactions, TransactionSerializerV1)
    else:
        logger.info(f"Getting transactions for {len(account_ids)} client(s)...")
        for account_id in account_ids:
            transactions = api_client.action(
                document,
                ["GetTransactions"],
                params={
                    "Account": account_id,
                    "TransactionTypeID": Transaction.TYPE_CHOICES.inflow,
                }
            )
            count += _save_records(transactions, TransactionSerializerV1)

    logger.info(f"Successfully retrieved transactions for {count} client(s)!")
    return count


@dramatiq.actor(max_retries=0, time_limit=60000)
def update_registry_client_record(client_id):
    """
    Update or create a Client record at the registry.
    :param client_id: The 'id' of the Client instance to replicate to the registry.
    :return:
    """

    client = Client.objects.get(id=client_id)
    api_client = coreapi.Client(transports=[transports.RegistryHTTPTransport()])
    document = RegistryDocument()

    surname = ""
    extra = {}

    if client.is_individual:
        surname = client.juristic_person_individual.contact.last_name

        extra["FirstName"] = client.juristic_person_individual.get_short_name()

        time = datetime.combine(client.juristic_person_individual.date_of_birth, datetime.min.time())
        extra["DateOfBirth"] = utils.get_registry_date_string_from_datetime(time)

        # TODO: This might break if the type names are ever changed in the database.
        identifier_type_mappings = {
            "identity document": "I",
            "international passport": "P",
            "driver's license": "R",
        }

        extra["IdentificationType"] = identifier_type_mappings[
            client.juristic_person_individual.identifier_type.type.lower()
        ]

        extra["Nationality"] = str(client.juristic_person_individual.nationality)
        extra["ResidentStatus"] = client.juristic_person_individual.resident_status

    if client.is_company or client.is_trust:
        # Not used on backend as we always assume registration documents will be used - hard code to 'Registration'.
        extra["IdentificationType"] = "R"

        surname = client.get_full_name()
        extra["ContactPerson"] = client.juristic_person.contact.get_full_name()

    params = {
        "ClientID": client.client_id,
        "Account": client.account_id,
        "BrokerID": list(Broker.objects.all())[
            0
        ].registry_id,  # TODO: Assumes only one broker in table.
        "ClientType": "I" if client.is_individual else "C",
        # TODO: Only works for currently configured client groups: Institutional, Private, Regular.
        "ClientGroupCode": client.client_group.name[0].upper(),
        "Surname": surname,
        "IdentitificationNumber": client.juristic_person.identifier,
        "ResidentialAddressLine1": client.juristic_person.residential_address.line_1,
        "ResidentialAddressLine2": client.juristic_person.residential_address.line_2,
        "ResidentialAddressLine3": None,  # Not used at the moment.
        "ResidentialCity": client.juristic_person.residential_address.city,
        "ResidentialPostalCode": client.juristic_person.residential_address.post_code,
        "PostalAddressLine1": client.juristic_person.postal_address.line_1,
        "PostalAddressLine2": client.juristic_person.postal_address.line_2,
        "PostalAddressLine3": None,  # Not used at the moment.
        "PostalCity": client.juristic_person.postal_address.city,
        "PostalCode": client.juristic_person.postal_address.post_code,
        "CountryOfDomicile": str(client.juristic_person.country_of_domicile),
        "Email": client.juristic_person.contact.email_address,
        "Cell": str(client.juristic_person.contact.cell_phone),
        "FICACompliant": "Y" if client.juristic_person.fica_compliant is True else "N",
        "DWTExcemptCd": client.dwt_exemption_code,
        "DWTOverridePerc": client.dwt_percentage,
        "IWTExemptCd": None,  # Not used at the moment.
        "IWTOverridePerc": 0,  # Not used at the moment.
        "TaxID": client.juristic_person.tax_number,
    }

    params = {**params, **extra}

    # TODO: check if registry has assigned a client and account ID?
    response = api_client.action(document, ["CreateUpdateClient"], params)

    if response["Result"] == 1:
        # Success
        logger.info(f"Updated registry client record for {client}. ClientID: "
                     f"{response['ClientID']}, Account: {response['Account']}, BrokerID: {response['BrokerID']}.")
    else:
        logger.error(f"Error updating registry client record for {client}: "
                     f"{response['ResponseId']} - {response['Reason']}.")
