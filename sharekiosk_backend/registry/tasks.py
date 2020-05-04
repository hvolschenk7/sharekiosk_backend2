import logging
from datetime import datetime

import dramatiq
import requests
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from django_tenants.utils import get_public_schema_name
from rest_framework.exceptions import ValidationError as DRFValidationError
from dramatiq.results import ResultError

from sharekiosk_backend.brokers.models import Broker
from sharekiosk_backend.registry import utils
from sharekiosk_backend.core import utils as core_utils
from sharekiosk_backend.registry.models import Transaction, Account, Position
from .api.client import RegistryClient
from ..registry.api.serializers import (
    AccountSerializerV1,
    PositionSerializerV1,
    TransactionSerializerV1,
)
from ..clients.models import Client, CashInstruction
from ..core.models import ConnectionStatus
from django.utils.translation import ugettext_lazy as _

logger = logging.getLogger(__name__)

# TODO: This might break if the type names are ever changed in the database.
IDENTIFIER_TYPE_MAPPINGS = {
    "identity document": "1",
    "international passport": "2",
    "driver's license": "4",
}

# TODO: This might break if the client group names are ever changed in the database.
CLIENT_GROUP_CODE_MAPPINGS = {"private": "0", "institutional": "1", "regular": "2"}


# Don't retry - next scheduled check should only be 60 seconds away
@dramatiq.actor(max_retries=0, time_limit=30_000)
def check_registry_connection():
    """
    Check the status of the connection to the 4AX registry.

    Will update the relevant ConnectionStatus database entry.

    :return: The newly created or updated ConnectionStatus object for the registry system.
    """

    return ConnectionStatus.update_or_create(
        settings.REGISTRY_API_HOST, int(settings.REGISTRY_API_PORT)
    )


def _is_online(retries_so_far, exception):
    connection = check_registry_connection()
    return connection.status == ConnectionStatus.STATUS_CHOICES.online


def _pre_process_cash_transaction(trade_id, trade_id_counters, serialized_data):

    if serialized_data["symbol"] == Transaction.CASH_SYMBOL and (
        not trade_id
        or serialized_data["description"].lower() in ["cash deposit", "cash_withdrawal"]
    ):
        # This is a cash instruction without a trade_id assigned, or a deposit / withdrawal of which there
        # might be multiple occurrences on the same date - check for collisions
        key = (
            f"{serialized_data['account_id']}:{trade_id}:"
            f"{serialized_data['date'].date()}"
        )

        counter = trade_id_counters.get(key, 0) + 1

        if not trade_id:
            # No trade_id exists: create a sequential one
            serialized_data["trade_id"] = str(counter)
            logger.debug(f"Generating trade_id {counter} for {serialized_data}")
        elif counter > 1:
            # Collision detected for this trade_id: append a counter
            serialized_data["trade_id"] = f"{trade_id}_{counter}"
            logger.info(
                f"Resolving trade_id collision {trade_id}_{counter} for {serialized_data}"
            )

        trade_id_counters[key] = counter


def _save_registry_records(records, serializer_class, max_days=None):
    unique_clients = set()
    trade_id_counters = {}
    now = timezone.now()

    for entry in records:
        try:
            # Best effort approach: We do not have control over the data quality / integrity in the registry system,
            # so we try to serialize each registry record and just log any failures that occur. These will then
            # require manual intervention to resolve :(

            serializer = serializer_class(data=entry)
            try:
                serializer.instance = serializer_class.Meta.model.objects.get(
                    id=entry["id"]
                )
            except serializer_class.Meta.model.DoesNotExist:
                # Instance does not exists - will result in a 'create' when we call save() later on.
                pass

            serializer.is_valid(raise_exception=True)

            if max_days is not None:
                try:
                    days_ago = (now - serializer.validated_data["date"]).days
                    if days_ago > max_days:
                        # Optimisation to reduce runtime: skip Transactions that are more than max_days days old.
                        continue
                except KeyError:
                    # Not a Transaction - continue
                    pass

            try:
                trade_id = serializer.validated_data["trade_id"]
                # This is a Transaction type entry - do pre-processing
                _pre_process_cash_transaction(
                    trade_id, trade_id_counters, serializer.validated_data
                )
            except KeyError:
                # This is a Holdings type entry, no pre-processing required
                pass

            serializer.save()

            unique_clients.add(serializer.validated_data["account_id"])
        except DRFValidationError as e:
            logger.error(f"Error trying to save registry record: {entry} ({e}).")

    return len(unique_clients)


# Retry while registry server is available, don't wait more than 30 minutes before retry, timeout after 10 minutes
@dramatiq.actor(retry_when=_is_online, max_backoff=1_800_000, time_limit=600_000)
def get_accounts(*args, broker_id=None):
    """
    Get accounts from the 4AX registry.

    This function will create or update the relevant Account database entries.

    :param broker_id: The registry-assigned broker ID to retrieve holdings for.
    synced.
    :return: None.
    """
    if broker_id is None:
        broker = Broker.objects.get(schema_name=get_public_schema_name())
        broker.activate()
        broker_id = broker.registry_id
        logger.info(f"No broker ID provided, defaulting to '{broker_id}'...")
    else:
        Broker.objects.get(registry_id=broker_id).activate()

    with requests.Session() as session:
        api_client = RegistryClient(session=session)

        logger.info(f"Getting accounts for all '{broker_id}' client(s)...")
        results = api_client.request("GET", "accounts")

        if results["success"] is not True:
            raise ResultError(
                f"Error getting accounts: "
                f"{results['status']} - {results['message']}."
            )

    logger.info(f"Data received, updating database...")
    unique_clients = set()

    for entry in results["data"]:
        try:
            # Best effort approach: We do not have control over the data quality / integrity in the registry system,
            # so we try to serialize each registry record and just log any failures that occur. These will then
            # require manual intervention to resolve :(
            serializer = AccountSerializerV1(data=entry)
            try:
                serializer.instance = Account.objects.get(id=entry["id"])
            except Account.DoesNotExist:
                # Instance does not exists - will result in a 'create' when we call save() later on.
                pass

            serializer.is_valid(raise_exception=True)
            serializer.save()

            unique_clients.add(serializer.validated_data["id"])
        except DRFValidationError as e:
            logger.error(f"Error trying to save Account record: {entry} ({e}).")

    count = len(unique_clients)
    logger.info(f"Successfully retrieved accounts for {count} client record(s)!")

    return count


# Retry while registry server is available, don't wait more than 30 minutes before retry, timeout after 10 minutes
@dramatiq.actor(retry_when=_is_online, max_backoff=1_800_000, time_limit=600_000)
def get_positions(*args, broker_id=None, account_ids=None):
    """
    Get positions from the 4AX registry for the security holders that are linked to the broker.

    This function will create or update the relevant Holdings database entries.

    :param broker_id: The registry-assigned broker ID to retrieve holdings for.
    :param account_ids: A list of Client.account_ids to pull holdings for.
    :return: None.
    """
    if broker_id is None:
        broker = Broker.objects.get(schema_name=get_public_schema_name())
        broker.activate()
        broker_id = broker.registry_id
        logger.info(f"No broker ID provided, defaulting to '{broker_id}'...")
    else:
        Broker.objects.get(registry_id=broker_id).activate()

    with requests.Session() as session:
        api_client = RegistryClient(session=session)

        if account_ids is None or len(account_ids) == 0:
            logger.info(f"Getting positions for all '{broker_id}' client(s)...")
            results = api_client.request(
                "GET", "positions", params={"authorized_user_id": broker_id}
            )
        else:
            logger.info(f"Getting positions for {len(account_ids)} client(s)...")
            results = api_client.request(
                "GET", "positions", params={"accounts": account_ids}
            )

    if results["success"] is not True:
        raise ResultError(
            f"Error getting positions: {results['status']} - {results['message']}."
        )

    logger.info(f"Data received, updating database...")
    unique_clients = set()

    for entry in results["data"]:
        try:
            # Best effort approach: We do not have control over the data quality / integrity in the registry system,
            # so we try to serialize each registry record and just log any failures that occur. These will then
            # require manual intervention to resolve :(
            serializer = PositionSerializerV1(data=entry)
            try:
                serializer.instance = Position.objects.get(
                    account_id=entry["account_id"]
                )
            except Position.DoesNotExist:
                # Instance does not exists - will result in a 'create' when we call save() later on.
                pass

            serializer.is_valid(raise_exception=True)
            serializer.save()

            unique_clients.add(serializer.validated_data["account_id"])
        except DRFValidationError as e:
            logger.error(f"Error trying to save Position record: {entry} ({e}).")

    count = len(unique_clients)

    logger.info(f"Successfully pulled positions for {count} client record(s)!")
    return count


# Retry while registry server is available, don't wait more than 30 minutes before retry, timeout after 10 minutes
@dramatiq.actor(retry_when=_is_online, max_backoff=1_800_000, time_limit=600_000)
@transaction.non_atomic_requests
def get_transactions(*args, broker_id=None, account_ids=None, max_days=None):
    """
    Get transaction information from the 4AX registry using either the broker_id or specific list of client Account
    IDs. If neither of these input parameters are provided then transactions will be retrieved for all existing Client
    objects in the database.

    This function will create or update the relevant Transaction database entries.

    :param broker_id: The registry-assigned broker ID to get transactions for.
    :param account_ids: A list of client Account IDs to get transactions for.
    :param max_days: The maximum number of days' worth of history to retrieve. Records older than this will not be
    synced.
    :return: None.
    """
    if broker_id is None:
        broker = Broker.objects.get(schema_name=get_public_schema_name())
        broker.activate()
        broker_id = broker.registry_id
        logger.info(f"No broker ID provided, defaulting to '{broker_id}'...")
    else:
        broker = Broker.objects.get(registry_id=broker_id).activate()

    with requests.Session() as session:
        api_client = RegistryClient(session=session)

        count = 0

        if account_ids is None or len(account_ids) == 0:
            logger.info(f"Getting transactions for all '{broker_id}' client(s)...")
            results = api_client.request(
                "GET", "transactions", params={"firm_id": broker.registry_id}
            )

            if results["success"] is not True:
                raise ResultError(
                    f"Error getting accounts: "
                    f"{results['status']} - {results['message']}."
                )

            logger.info(f"Data received, updating database...")
            count += _save_registry_records(
                results["data"], TransactionSerializerV1, max_days=max_days
            )
        else:
            logger.info(f"Getting transactions for {len(account_ids)} client(s)...")
            for account_id in account_ids:
                results = api_client.request(
                    "GET",
                    "transactions",
                    params={
                        "account": account_id,
                        "TransactionTypeID": Transaction.TYPE_CHOICES.inflow,
                    },
                )

                if results["success"] is not True:
                    raise ResultError(
                        f"Error getting accounts: "
                        f"{results['status']} - {results['message']}."
                    )

                logger.info(f"Data received, updating database...")
                count += _save_registry_records(
                    results["data"], TransactionSerializerV1, max_days=max_days
                )

    logger.info(f"Successfully retrieved transactions for {count} client record(s)!")

    recons = CashInstruction.objects.recon_cash_instructions()
    if len(recons) > 0:
        logger.info(f"Successfully reconciled {len(recons)} cash instruction(s)!")

    return count


def _sync_required(client):
    if not client.registry_sync_active:
        logger.info(
            f"Skipping registry sync: syncing has not been activated for {client}."
        )
        return False

    if client.has_been_synced:
        logger.info(f"Skipping registry sync for {client}: no changes since last sync.")
        return False

    return True


def _validate_registry_links(db_client: Client, registry_client):
    if (
        db_client.client_id is None
        or len(db_client.client_id) == 0
        or db_client.account_id is None
        or len(db_client.account_id) == 0
    ):
        # Linking a new client, use registry-provided IDs
        db_client.client_id = registry_client["ClientID"]
        db_client.account_id = registry_client["Account"]
        logger.info(
            f"Creating new broker links for client {db_client}: "
            f"ClientID {db_client.client_id}, Broker Account # {db_client.account_id}"
        )
    else:
        # Updating an existing client, expect all numbers to match
        if (
            db_client.client_id != registry_client["ClientID"]
            or db_client.account_id != registry_client["Account"]
        ):
            raise ValidationError(
                _(
                    "Registry broker link mismatch detected for client {db_client}:"
                    "ClientIDs %(client_db_id)s/%(client_registry_id)s, "
                    "Broker Account #s %(broker_acc_id)s/%(registry_acc_id)s"
                ),
                code="invalid_registry_links",
                params={
                    "client_db_id": db_client.client_id,
                    "client_registry_id": registry_client["ClientID"],
                    "broker_acc_id": db_client.account_id,
                    "registry_acc_id": registry_client["Account"],
                },
            )


# Retry while registry server is available, don't wait more than 30 minutes before retry, timeout after 5 minutes
@dramatiq.actor(retry_when=_is_online, max_backoff=1_800_000, time_limit=300_000)
def sync_registry_client_record(client_id, broker_registry_id, do_create: bool = False):
    """
    Update or create a Client record at the registry.

    :param client_id: The 'id' of the Client instance to replicate to the registry.
    :param broker_registry_id: The submitting broker's registry ID.
    :param do_create: True if the account is being created for the first time, False if we are syncing an
    existing account.
    """

    Broker.objects.get(registry_id=broker_registry_id).activate()

    client = Client.objects.select_related().get(id=client_id)
    if not _sync_required(client):
        # Nothing to do
        return

    extra = {}

    if client.is_individual:
        extra["investor_type"] = "0"
        extra["first_name"] = client.juristic_person_individual.get_short_name()

        time = datetime.combine(
            client.juristic_person_individual.date_of_birth,
            datetime.min.time(),
            tzinfo=timezone.utc,
        )
        extra["date_of_birth"] = int(time.timestamp()) * 1_000

        extra["id_type"] = IDENTIFIER_TYPE_MAPPINGS[
            client.juristic_person_individual.identifier_type.type.lower()
        ]

        extra["nationality"] = str(client.juristic_person_individual.nationality)
        # extra["ResidentStatus"] = client.juristic_person_individual.resident_status

    else:
        extra["investor_type"] = "1"
        extra["first_name"] = client.juristic_person_individual.contact.first_name
        # Not used on backend as we always assume registration documents will be used - hard code to 'Registration'.
        extra["id_type"] = "3"  # Corporation
        extra["corporation_name"] = client.get_full_name()
        # TODO: Cater for different corporation types?
        # extra["corporation_type"] = 0

    params = {
        "surname": client.juristic_person_individual.contact.last_name,
        "id_number": client.juristic_person.identifier,
        "tax_number": client.juristic_person.tax_number
        if client.juristic_person.tax_number is not None
        else "None",
        # TODO: Agree to remove this field?
        "tax_rate": client.dwt_percentage,
        "cell_phone_number": str(client.juristic_person.contact.cell_phone),
        "fica_status": "1" if client.juristic_person.fica_compliant is True else "0",
        "residential_address": ",".join(
            [
                core_utils.value_or_empty(
                    client.juristic_person.residential_address.line_1
                ).strip(),
                core_utils.value_or_empty(
                    client.juristic_person.residential_address.line_2
                ).strip(),
            ]
        ),
        "residential_address_city": client.juristic_person.residential_address.city,
        # TODO: negotiate support for residential postal code?
        "ward": client.juristic_person.residential_address.province,
        # TODO: Agree to add this back in?
        # "ResidentialPostalCode": core_utils.value_or_empty(
        #     client.juristic_person.residential_address.post_code
        # ),
        "postal_address": ",".join(
            [
                core_utils.value_or_empty(
                    client.juristic_person.postal_address.line_1
                ).strip(),
                core_utils.value_or_empty(
                    client.juristic_person.postal_address.line_2
                ).strip(),
            ]
        ),
        "postal_address_city": client.juristic_person.postal_address.city,
        "postal_code": core_utils.value_or_empty(
            client.juristic_person.postal_address.post_code
        ),
        "nationality": str(client.juristic_person.residential_address.country),
        "country_of_domicile": str(client.juristic_person.residential_address.country),
        "email": client.juristic_person.contact.email_address,
        "dwt_exempt_code": client.dwt_exemption_code,
        "dwt_override_percent": client.dwt_percentage,
        "client_group_code": CLIENT_GROUP_CODE_MAPPINGS[
            client.client_group.name.lower()
        ],
    }

    params = {**params, **extra}

    with requests.Session() as session:
        api_client = RegistryClient(session=session)
        if do_create:
            params = {
                **params,
                **{"account_id": client.account_id, "firm_id": broker_registry_id},
            }
            results = api_client.request("POST", "/security_holders", content=params)
        else:
            results = api_client.request(
                "PATCH", f"/security_holders/{client.client_id}", content=params
            )

    if results["success"] is True:
        # Success
        with transaction.atomic():
            # Obtain a fresh lock on the client.
            client = Client.objects.select_for_update().get(id=client.id)
            client.registry_sync_time = timezone.now()
            client.client_id = results["data"]["id"]
            # Save only specific fields so that we do not change 'modified' timestamp again.
            client.save(update_fields=["client_id", "registry_sync_time"])
            logger.info(f"Updated registry sync timestamp for client '{client}'.")

        logger.info(
            f"Updated registry client record for security holder ID: "
            f"{client.client_id}, Account ID: {client.account_id}, "
            f"Firm ID: {broker_registry_id}."
        )
    else:
        raise ResultError(
            f"Error syncing registry client record for {client}: "
            f"{results['status']} - {results['message']}."
        )


# Retry while market is open, don't wait more than 30 minutes before retry, timeout after 5 minutes
@dramatiq.actor(
    retry_when=core_utils.is_market_open, max_backoff=1_800_000, time_limit=300_000
)
def submit_cash_instruction(instruction_id, broker_registry_id, broker_rep_registry_id):
    """
    Submit a new cash instruction to the registry.

    :param instruction_id: The 'id' of the CashInstruction instance to submit to the registry.
    :return:
    """

    Broker.objects.get(registry_id=broker_registry_id).activate()

    with transaction.atomic():
        instruction = (
            CashInstruction.objects.select_related(
                "client",
                "client__juristic_person_individual",
                "client__juristic_person_individual__contact",
                "client__juristic_person_company",
                "client__juristic_person_company__contact",
                "client__juristic_person_trust",
                "client__juristic_person_trust__contact",
            )
            .select_for_update(of=("self",))
            .get(id=instruction_id)
        )
        if not (
            instruction.status == CashInstruction.STATUS_CHOICES.pending
            or instruction.status == CashInstruction.STATUS_CHOICES.failed
        ):
            # Only try submitting the instruction if it has not been submitted before (i.e. it is 'pending') or
            # a previous attempt failed. Nothing to do.
            return

        extra = {
            # Add a reference number for this cash instruction. This will become Transaction.trade_id when we
            # do a get_transactions from the registry later on.
            "DepRefNo": instruction_id
        }
        if instruction.instruction_type == CashInstruction.TYPE_CHOICES.deposit:
            extra["DepositAmt"] = str(instruction.amount)
            extra["DepositDate"] = utils.get_registry_date_string_from_datetime(
                instruction.created
            )
        else:
            extra["WithdrawalAmt"] = str(abs(instruction.amount))

        params = {
            "ClientID": instruction.client.client_id,
            "Account": instruction.client.account_id,
            "BrokerID": broker_registry_id,
            "BrokerRepID": broker_rep_registry_id,
            "InstructionType": instruction.instruction_type,
        }

        params = {**params, **extra}

        with requests.Session() as session:
            api_client = RegistryClient(session=session)
            results = api_client.request("POST", "transaction/deposits", params)

        localtime = timezone.localtime()
        if results["success"] is True:
            # Success
            instruction.status = CashInstruction.STATUS_CHOICES.processed
            instruction.status_message = (
                f"Successfully processed by registry at {localtime:%H:%M:%S} "
                f"on {localtime:%Y-%m-%d}. Ref #: {instruction_id}."
            )

            # Save only specific fields so that we do not change 'modified' timestamp again.
            instruction.save(update_fields=["status", "status_message"])

            logger.info(f"Processed cash instruction '{instruction}'.")

            return  # Success, return to avoid catch-all exception below

        else:
            # Failed
            instruction.status = CashInstruction.STATUS_CHOICES.failed
            instruction.status_message = (
                f"Processing failed at {localtime:%H:%M:%S}"
                f" on {localtime:%Y-%m-%d}: {results['message']}."
            )
            # Save only specific fields so that we do not change 'modified' timestamp again.
            instruction.save(update_fields=["status", "status_message"])

    # We need the 'atomic' block to complete successfully so that status changes can be committed.
    # But we still want the dramatiq task to fail so that it can be re-tried. So raise exception.
    raise ResultError(
        f"Processing of cash instruction '{instruction}' failed: "
        f"{results['message']}. Ref #: {instruction_id}."
    )
