import datetime
import logging
from collections import defaultdict
from typing import Dict, List, Mapping, Union
from urllib import parse

import dramatiq
import requests
from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import ValidationError as DRFValidationError
from dramatiq.results import ResultError

from sharekiosk_backend.brokers.models import Broker
from sharekiosk_backend.core import utils as core_utils
from sharekiosk_backend.registry.models import Transaction, Account, Position
from sharekiosk_backend.encumbrances.models import Encumbrance
from sharekiosk_backend.encumbrances.utils import map_response_to_dict
from sharekiosk_backend.encumbrances.api.serializers.serializers import EncumbranceSerializer
from .api.client import RegistryClient
from ..clients.models import Client, CashInstruction
from ..core.models import ConnectionStatus
from ..registry.api.serializers.four_a_x import (
    AccountSerializer4AX,
    PositionSerializer4AX,
    TransactionSerializer4AX,
)
from django.utils.translation import gettext_lazy as _

logger = logging.getLogger(__name__)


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


def _get_accounts_by_broker(
    broker_ids: List[str] = None, account_ids: List[str] = None
):
    params = []

    if broker_ids:
        params.append(*(("firm_id", broker_id) for broker_id in broker_ids))
    if account_ids:
        params.append(*(("account", account_id) for account_id in account_ids))

    url = "accounts"
    if params:
        params = parse.urlencode(params)
        url += f"?{params}"

    with requests.Session() as session:
        logger.info(f"Getting accounts: {url}")

        api_client = RegistryClient(session=session)
        results = api_client.request("GET", url)

    if results["success"] is not True:
        raise ResultError(
            f"Error getting accounts: {results['status']} - {results['message']}."
        )

    logger.info(f"Received {len(results['data'])} Account records...")
    broker_accounts = defaultdict(dict)

    for entry in results["data"]:
        # Group selected broker and account entries by broker ID
        if (not broker_ids and not account_ids) or (
            broker_ids and entry["firm_id"] in broker_ids
        ):
            broker_accounts[entry["firm_id"]][entry["id"]] = entry
            continue

        if account_ids and entry["id"] in account_ids:
            broker_accounts[entry["firm_id"]][entry["id"]] = entry
            continue

    return broker_accounts


# Retry while registry server is available, don't wait more than 30 minutes before retry, timeout after 10 minutes
@dramatiq.actor(retry_when=_is_online, max_backoff=1_800_000, time_limit=600_000)
def get_accounts(*, broker_ids: List[str] = None, account_ids: List[str] = None) -> int:
    """
    Get Account information from the 4AX registry.

    This function will create or update the relevant Account database entries.

    :param broker_ids: The registry-assigned broker ID(s) to retrieve Account information for.
    :param account_ids: The Account ID(s) to retrieve information for.
    :return: The number of Clients for which Account records were retrieved / processed.
    """
    # NOTE: The registry API's seem to be quite permissive in terms of the input parameters that they will accept,
    # and they appear to just return the entire database if an error occurs. We filter the results ourselves so that
    # we do not rely on the registry providing the correct entries for the selection criteria that we provided.
    broker_accounts = _get_accounts_by_broker(
        broker_ids=broker_ids, account_ids=account_ids
    )

    total_synced_count = 0

    for broker_id in broker_accounts:
        try:
            with Broker.objects.get(registry_id=broker_id):

                if account_ids:
                    expected_client_ids = set(
                        Client.objects.values_list("client_id", flat=True).filter(
                            accounts__id__in=account_ids
                        )
                    )
                else:
                    expected_client_ids = set(
                        Client.objects.values_list("client_id", flat=True)
                        .fica_compliant()
                        .exclude(registry_sync_active=False)
                    )

                synced_client_ids = set()
                unknown_account_records = set()  # (client_id, account_id) tuple

                for entry in broker_accounts[broker_id].values():
                    try:
                        serializer = AccountSerializer4AX(data=entry)
                        try:
                            serializer.instance = Account.objects.select_related(
                                "client"
                            ).get(
                                id=entry["id"],
                            )
                        except Account.DoesNotExist:
                            # Instance does not exists - will result in a 'create' when we call save() later on.
                            pass

                        serializer.is_valid(raise_exception=True)
                        serializer.save()

                        synced_client_ids.add(entry["security_holder_id"])

                    except DRFValidationError as e:
                        if "does not exist" in e.detail.get("security_holder_id", ""):
                            # Error looking up the security holder ID
                            unknown_account_records.add(
                                (entry["security_holder_id"], entry["id"])
                            )
                        else:
                            logger.error(
                                f"Error trying to save Account '{entry['id']}' for Client ID "
                                f"'{entry['security_holder_id']}': {e}.",
                                extra={"account_record": entry},
                            )

                        continue

                if unknown_account_records:
                    logger.error(
                        f"The Registry provided Account information for {len(unknown_account_records)} "
                        f"unknown Client ID / Account ID pairs for broker '{broker_id}'!",
                        extra={"unknown_account_records": unknown_account_records},
                    )

                missing_client_ids = expected_client_ids - synced_client_ids

                if missing_client_ids:
                    missing_account_records = (
                        (
                            client.client_id,
                            client.account_id,
                            client.juristic_person.identifier,
                            client.juristic_person.get_full_name(),
                        )
                        for client in Client.objects.filter(
                        client_id__in=missing_client_ids
                    )
                    )

                    logger.error(
                        f"The Registry did not provide Account information for {len(missing_client_ids)} "
                        f"Client ID / Account ID pairs for broker '{broker_id}'!",
                        extra={"missing_account_records": missing_account_records},
                    )

                broker_synced_count = len(synced_client_ids)
                if broker_synced_count:
                    logger.info(
                        f"Successfully updated Account information for {broker_synced_count} Account record(s) for "
                        f"broker '{broker_id}'!"
                    )
                total_synced_count += broker_synced_count

        except Broker.DoesNotExist:
            logger.error(
                f"Broker {broker_id} does not exist! Skipping update of account information..."
            )
            continue

    return total_synced_count


# Retry while registry server is available, don't wait more than 30 minutes before retry, timeout after 10 minutes
@dramatiq.actor(retry_when=_is_online, max_backoff=1_800_000, time_limit=600_000)
def get_positions(
    *, broker_ids: List[str] = None, account_ids: List[str] = None
) -> int:
    """
    Get Positions information from the 4AX registry.

    This function will create or update the relevant Position database entries.

    :param broker_ids: The registry-assigned broker ID(s) to retrieve Position information for.
    :param account_ids: The Account ID(s) to retrieve information for.
    :return: The number of Clients for which Position records were retrieved / processed.
    """
    broker_ids = broker_ids or []
    account_ids = account_ids or []
    params = []

    if broker_ids:
        params.append(*(("firm_id", broker_id) for broker_id in broker_ids))
    if account_ids:
        params.append(*(("account", account_id) for account_id in account_ids))

    url = "positions"
    if params:
        params = parse.urlencode(params)
        url += f"?{params}"

    with requests.Session() as session:
        api_client = RegistryClient(session=session)
        all_data = []

        logger.info(f"Getting positions: {url}")
        results = api_client.request("GET", url)

        if results["success"] is not True:
            raise ResultError(
                f"Error getting positions: {results['status']} - {results['message']}."
            )

        all_data.extend(results["data"])

    unique_accounts = {entry["account_id"] for entry in all_data}
    logger.info(
        f"Received {len(all_data)} Position records for {len(unique_accounts)} Accounts. Updating database..."
    )

    broker_positions = defaultdict(list)

    # NOTE: The registry API's seem to be quite permissive in terms of the input parameters that they will accept,
    # and they appear to just return the entire database if an error occurs. We filter the results ourselves so that
    # we do not rely on the registry providing the correct entries for the selection criteria that we provided.
    for entry in all_data:
        # Group selected broker and position entries by broker ID
        if (not broker_ids and not account_ids) or (
            broker_ids and entry["firm_id"] in broker_ids
        ):
            broker_positions[entry["firm_id"]].append(entry)
            continue

        if account_ids and entry["account_id"] in account_ids:
            broker_positions[entry["firm_id"]].append(entry)
            continue

    total_synced_count = 0

    for broker_id in broker_positions:
        try:
            with Broker.objects.get(registry_id=broker_id):

                if account_ids:
                    expected_client_ids = set(
                        Client.objects.values_list("client_id", flat=True).filter(
                            accounts__id__in=account_ids
                        )
                    )
                else:
                    expected_client_ids = set(
                        Client.objects.values_list("client_id", flat=True)
                        .fica_compliant()
                        .exclude(registry_sync_active=False)
                    )

                synced_client_ids = set()
                unknown_position_records = set()  # (client_id, account_id) tuple

                for entry in broker_positions[broker_id]:
                    try:
                        serializer = PositionSerializer4AX(data=entry)
                        try:
                            serializer.instance = Position.objects.select_related(
                                "account", "account__client"
                            ).get(
                                account_id=entry["account_id"],
                                security_id=entry["security_id"],
                            )
                        except Position.DoesNotExist:
                            # Instance does not exists - will result in a 'create' when we call save() later on.
                            pass

                        serializer.is_valid(raise_exception=True)
                        serializer.save()

                        synced_client_ids.add(entry["security_holder_id"])

                    except DRFValidationError as e:
                        if "object does not exist" in e.detail.get("account", [""])[0]:
                            # Error looking up the security holder ID
                            unknown_position_records.add(
                                (entry["security_holder_id"], entry["account_id"])
                            )
                        else:
                            logger.error(
                                f"Error trying to save Position for Account '{entry['account_id']}' for Client ID "
                                f"'{entry['security_holder_id']}': {e}.",
                                extra={"position_record": entry},
                            )

                        continue

                if unknown_position_records:
                    logger.error(
                        f"The Registry provided Position information for {len(unknown_position_records)} "
                        f"unknown Client ID / Account ID pairs for broker '{broker_id}'!",
                        extra={"unknown_position_records": unknown_position_records},
                    )

                missing_client_ids = expected_client_ids - synced_client_ids

                if missing_client_ids:
                    missing_position_records = (
                        (
                            client.client_id,
                            client.account_id,
                            client.juristic_person.identifier,
                            client.juristic_person.get_full_name(),
                        )
                        for client in Client.objects.filter(
                        client_id__in=missing_client_ids
                    )
                    )

                    logger.warning(
                        f"The Registry did not provide Position information for "
                        f"{len(missing_client_ids)} Client ID / Account ID pairs for broker '{broker_id}'!",
                        extra={"missing_position_records": missing_position_records},
                    )

                broker_synced_count = len(synced_client_ids)
                if broker_synced_count:
                    logger.info(
                        f"Successfully updated Position information for {broker_synced_count} Client record(s) for "
                        f"broker '{broker_id}'!"
                    )
                total_synced_count += broker_synced_count

        except Broker.DoesNotExist:
            logger.error(
                f"Broker {broker_id} does not exist! Skipping update of position information..."
            )
            continue

    return total_synced_count


# Retry while registry server is available, don't wait more than 30 minutes before retry, timeout after 10 minutes
@dramatiq.actor(retry_when=_is_online, max_backoff=1_800_000, time_limit=600_000)
def get_encumbrances(
    *, broker_ids: List[str] = None, account_ids: List[str] = None
) -> int:
    """
    Get Encumbrances information from the 4AX registry.

    This function will create or update the relevant Encumbrance database entries.

    :param broker_ids: The registry-assigned broker ID(s) to retrieve Encumbrance information for.
    :param account_ids: The Account ID(s) to retrieve information for.
    :return: The number of Clients for which Encumbrance records were retrieved / processed.
    """
    broker_ids = broker_ids or []
    account_ids = account_ids or []
    params = []

    if broker_ids:
        params.append(*(("firm_id", broker_id) for broker_id in broker_ids))
    if account_ids:
        params.append(*(("account", account_id) for account_id in account_ids))

    url = "encumbrances"
    if params:
        params = parse.urlencode(params)
        url += f"?{params}"

    with requests.Session() as session:
        api_client = RegistryClient(session=session)
        all_data = []

        logger.info(f"Getting encumbrances: {url}")
        results = api_client.request("GET", url)

        if results["success"] is not True:
            raise ResultError(
                f"Error getting encumbrances: {results['status']} - {results['message']}."
            )

        all_data.extend(results["data"])

    unique_accounts = {entry['items'][0]['account'] for entry in all_data}
    logger.info(
        f"Received {len(all_data)} Encumbrance records for {len(unique_accounts)} Accounts. Updating database..."
    )

    total_synced_count = 0
    registry_ids = set(Encumbrance.objects.all().values_list("registry_id", flat=True).distinct())
    client_ids = set(
        Client.objects.values_list("client_id", flat=True)
        .fica_compliant()
        .exclude(registry_sync_active=False)
    )

    synced_account_ids = set()
    synced_registry_ids = set()
    unknown_encumbrance_records = set()

    for entry in all_data:
        entry = map_response_to_dict(entry)
        if entry["account"] in client_ids:
            try:
                serializer = EncumbranceSerializer(data=entry)
                try:
                    serializer.instance = Encumbrance.objects.get(registry_id=entry["registry_id"],
                                                                  security_id=entry["security_id"],
                                                                  account=entry["account"])
                except Encumbrance.DoesNotExist:
                    pass

                serializer.is_valid(raise_exception=True)
                serializer.save()
                synced_account_ids.add(entry["account"])
                synced_registry_ids.add(entry["registry_id"])
            except DRFValidationError as e:
                if "object does not exist" in e.detail.get("account", [""])[0]:
                    # Error looking up the account id
                    unknown_encumbrance_records.add(
                        (entry["registry_id"], entry["account"])
                    )
                else:
                    logger.error(
                        f"Error trying to save Encumbrance for Account '{entry['account']}'",
                        extra={"encumbrance_record": entry},
                    )
                continue

    if unknown_encumbrance_records:
        logger.error(
            f"The Registry provided Encumbrance information for {len(unknown_encumbrance_records)} "
            f"unknown Client ID / Account ID!",
            extra={"unknown_encumbrance_records": unknown_encumbrance_records},
        )

    missing_registry_ids = registry_ids - synced_registry_ids

    logger.warning(
        f"The Registry did not provide Encumbrance information for "
        f"{len(missing_registry_ids)} Registry ID(s)!",
        extra={"missing_registry_ids": missing_registry_ids},
    )

    broker_synced_count = len(synced_account_ids)
    if broker_synced_count:
        logger.info(
            f"Successfully updated Encumbrance information for {broker_synced_count} Account record(s)"
        )
    total_synced_count += broker_synced_count

    return total_synced_count


def _get_consolidated_transactions(
    *, broker_ids: List[str] = None, account_ids: List[str] = None, max_days: int = None
) -> Mapping:
    """
    Get consolidated transaction results from the registry for the provided selection criteria.

    This might involve multiple calls to the same REST API as it does not currently support all of the input parameters
    that we need in order to retrieve all requested transactions via a single call.

    :return: A dictionary of transaction entries retrieved from the registry system, indexed by Broker registry_id.
    """
    broker_ids = broker_ids or []
    account_ids = account_ids or []
    params = []

    if broker_ids:
        params.append(*(("firm_id", broker_id) for broker_id in broker_ids))
    if account_ids:
        params.append(*(("account_id", account_id) for account_id in account_ids))

    if max_days is not None:
        # WORKAROUND: Since 'from' is a reserved Python keyword we cannot pass it as a parameter to RegistryClient
        # Add it to the URL instead
        from_ts = timezone.now() - datetime.timedelta(days=max_days)
        from_ts = int(from_ts.timestamp())
        params.append(("from", from_ts))

    url = "transactions"
    if params:
        params = parse.urlencode(params)
        url += f"?{params}"

    with requests.Session() as session:
        api_client = RegistryClient(session=session)
        all_results = []

        logger.info(f"Getting transactions: {url}")
        results = api_client.request("GET", url)

        if results["success"] is not True:
            raise ResultError(
                f"Error getting transactions: {results['status']} - {results['message']}."
            )

        all_results.extend(results["data"])

    result_index = defaultdict(defaultdict)

    # NOTE: The registry API's seem to be quite permissive in terms of the input parameters that they will accept,
    # and they appear to just return the entire database if an error occurs. We filter the results ourselves so that
    # we do not rely on the registry providing the correct entries for the selection criteria that we provided.
    for result in all_results:
        # Group selected broker and transaction entries by broker ID
        if (not broker_ids and not account_ids) or (
            broker_ids and result["firm_id"] in broker_ids
        ):
            result_index[result["firm_id"]][result["id"]] = result
            continue

        if account_ids and result["account_id"] in account_ids:
            result_index[result["firm_id"]][result["id"]] = result
            continue

    return result_index


def _filter_up_to_date_transactions(broker_results: Dict):
    """
    Discard transaction entries that are already in sync with the local database. This is an optimization that allows
    us to avoid having to do individual database queries for each and every transaction.

    :param broker_results: The list of results to check.
    """
    # Get all of the transaction timestamps from the database so that we can detect stale transactions that need to be
    # updated.
    modified_tss = {
        registry_id: modified
        for registry_id, modified in Transaction.objects.values_list(
            "registry_id",
            "modified"
            # NOTE: Don't need to include firm_id as the relevant broker tenant should already be active at this point.
        ).filter(registry_id__in=broker_results)
    }

    for registry_id, result in list(broker_results.items()):
        updated_at_ts = datetime.datetime.strptime(
            f"{result['updated_at']}", "%Y-%m-%dT%H:%M:%S.%fZ"
        )
        updated_at_ts = timezone.make_aware(updated_at_ts, settings.DEFAULT_UTC_TIMEZONE)

        try:
            if updated_at_ts <= modified_tss[registry_id]:
                # Transaction already exists in DB and timestamp has not changed - filter.
                del broker_results[registry_id]
            # Implicit: timestamps do not match! Transaction should be crated.
        except KeyError:
            # Transaction does not exist locally and should be created - ok.
            continue


# Retry while registry server is available, don't wait more than 30 minutes before retry, timeout after 10 minutes
@dramatiq.actor(retry_when=_is_online, max_backoff=1_800_000, time_limit=600_000)
def _do_recons(broker_id):
    """
    Try to reconcile CashInstructions that have already been processed against the registry Transaction log.
    """
    from sharekiosk_backend.registry.models import Transaction

    num_reconciled = 0

    with Broker.objects.get(registry_id=broker_id):

        # Find all unmatched CashInstructions that have been processed by registry
        unreconciled_instructions = {
            instruction.pop("id"): instruction
            for instruction in CashInstruction.objects.values(
                "id", "account_id", "registry_id", "type", "reference"
            ).filter(
                Q(status=CashInstruction.STATUS_CHOICES.processed)
                & (Q(transaction_id=None) | Q(transaction_id=""))
            )
        }

        account_ids = {
            instruction["account_id"]
            for instruction in unreconciled_instructions.values()
        }
        # All deposit / withdrawal Transactions for the affected accounts
        transactions = Transaction.objects.filter(
            account_id__in=account_ids,
            type__in=[
                CashInstruction.TYPE_CHOICES.deposit,
                CashInstruction.TYPE_CHOICES.withdraw,
            ],
        )

        # Update CashInstructions
        for id_, instruction in {**unreconciled_instructions}.items():
            try:
                matched_transaction = transactions.get(
                    account_id=instruction["account_id"],
                    trade_id=instruction["registry_id"],
                    type=instruction["type"],
                )
            except Transaction.DoesNotExist:
                # No transaction for this cash instruction - skipp
                continue

            with transaction.atomic():
                # Acquire lock for update
                unreconciled = CashInstruction.objects.select_for_update(
                    of=("self",)
                ).get(id=id_)

                unreconciled.status = CashInstruction.STATUS_CHOICES.reconciled
                unreconciled.status_message = (
                    f"Reconciled with Transaction ID {matched_transaction.id}"
                )
                unreconciled.transaction_id = matched_transaction.id

                # Avoid updating the 'modified' field on reconciliation
                unreconciled.save(
                    update_fields=["status", "status_message", "transaction_id"], system_modified=True
                )

                num_reconciled += 1
                del unreconciled_instructions[id_]

        if num_reconciled:
            logger.info(
                f"Reconciled {num_reconciled} cash instructions against the transaction log."
            )

        if unreconciled_instructions:
            # Whatever un-reconciled CashInstructions remain are either still waiting to be processed by the registry,
            # or have been rejected.
            _check_rejections(unreconciled_instructions)


def _check_rejections(unreconciled: Mapping):
    from ..clients.api.serializers.four_a_x import CashInstructionSerializer4AX

    logger.info(
        f"Checking for registry rejections for {len(unreconciled)} cash instructions..."
    )

    # OPTIMIZATION: We look up the 'rejected' status mapping from the serializer so that we can filter
    # the results quickly without having to serialize each record retrieved from the registry first, which will
    # be unnecessary for all but the handful of rejected cash instructions.
    status_mappings = {
        value: key
        for key, value in CashInstructionSerializer4AX.STATUS_MAPPINGS.items()
    }
    rejected_status = status_mappings[CashInstruction.STATUS_CHOICES.rejected]
    rejected = {}

    with requests.Session() as session:
        api_client = RegistryClient(session=session)

        for type_ in ["deposits", "withdrawals"]:

            logger.info(f"Getting list of {type_[:-1]} instructions...")
            # TODO: Limit results retrieved if the registry ever supports more input parameters to this API endpoint.
            results = api_client.request("GET", f"transactions/{type_}")

            if results["success"] is not True:
                raise ResultError(
                    f"Error getting cash instructions: {results['status']} - {results['message']}."
                )

            # Filter to retain only the 'rejected' cash instruction results
            for result in results["data"]:

                if result["status"] == rejected_status:
                    rejected[result["items"][0]["broker_reference_id"]] = result

                elif result["is_removed"]:
                    # The 4AX registry also has the ability to manually remove an instruction without it being rejected.
                    # We treat this as a rejection as well and add some helpful text to provide additional context.
                    if not result["reject_text"]:
                        result[
                            "reject_text"
                        ] = "The registry removed this instruction manually."

                    rejected[result["items"][0]["broker_reference_id"]] = result

    num_rejected = 0
    # Process all rejections that have been found
    for id_, instruction in unreconciled.items():

        try:
            rejected_instruction = rejected[instruction["reference"]]
        except KeyError:
            # Not a rejected instruction - ignore
            continue

        reject_ts = datetime.datetime.strptime(
            f"{rejected_instruction['update_ts']}", "%Y-%m-%dT%H:%M:%S.%fZ"
        )

        with transaction.atomic():
            instruction = CashInstruction.objects.select_for_update(of=("self",)).get(
                id=id_
            )

            instruction.status = CashInstruction.STATUS_CHOICES.rejected
            instruction.status_message = (
                f"Rejected by registry at {reject_ts:%H:%M:%S} "
                f"on {reject_ts:%Y-%m-%d} - ({rejected_instruction['reject_reason']}) "
                f"{rejected_instruction['reject_text']}"
            )

            # Save only specific fields so that we do not change 'modified' timestamp again.
            instruction.save(update_fields=["status", "status_message"], system_modified=True)
            num_rejected += 1

    if num_rejected:
        logger.info(f"{num_rejected} cashinstructions have been rejected!")


# Retry while registry server is available, don't wait more than 30 minutes before retry, timeout after 10 minutes
@dramatiq.actor(retry_when=_is_online, max_backoff=1_800_000, time_limit=600_000)
def get_transactions(
    *, broker_ids: List[str] = None, account_ids: List[str] = None, max_days: int = None
) -> int:
    """
    Get transaction information from the 4AX registry using either the broker_id or the specified list of client Account
    IDs. If neither of these input parameters are provided then transactions will be retrieved for ALL existing Client
    objects in the database.

    This function will create or update the relevant Transaction database entries.

    :param broker_ids: The registry-assigned broker ID(s) to retrieve Transaction information for.
    :param account_ids: The Account ID(s) to retrieve information for.
    :param max_days: The maximum number of days of transaction history to obtain.
    :return: The number of Clients for which Transaction records were retrieved / processed.
    """
    result_index = _get_consolidated_transactions(
        broker_ids=broker_ids, account_ids=account_ids, max_days=max_days
    )
    total_results = sum(
        [len(broker_results) for broker_results in result_index.values()]
    )

    logger.info(f"Data received for {total_results} records, updating database...")
    unique_clients = set()

    # TODO: Remove logging of the 'missing accounts' once live on new system and historical records cleaned up.
    missing_accounts = set()

    for broker_id, broker_results in result_index.items():
        try:
            with Broker.objects.get(registry_id=broker_id):

                _filter_up_to_date_transactions(
                    broker_results
                )  # Ignore Transactions that have not changed.
                for registry_id, result in broker_results.items():
                    try:
                        serializer = TransactionSerializer4AX(data=result)
                        try:
                            serializer.instance = Transaction.objects.select_related(
                                "account", "account__client"
                            ).get(registry_id=registry_id)

                        except Transaction.DoesNotExist:
                            # Instance does not exists - will result in a 'create' when we call save() later on.
                            pass

                        serializer.is_valid(raise_exception=True)
                        serializer.save()

                        unique_clients.add(serializer.instance.account.client_id)

                    except DRFValidationError as e:
                        try:
                            if e.detail["account"][0].code == "does_not_exist":
                                missing_accounts.add(result["account_id"])
                        except LookupError:
                            # Not a missing account error - carry on.
                            pass

                        logger.error(
                            f"Error trying to save Transaction record for account '{result['account_id']}': {e}.",
                            extra={"record": result},
                        )
                        continue

                _do_recons.send_with_options(args=(broker_id,))

        except Broker.DoesNotExist:
            logger.error(
                f"Broker {broker_id} does not exist! Skipping update of transaction information..."
            )
            continue

    if missing_accounts:
        logger.warning(
            f"The following list of account numbers do not exist on the system; no transactions could be "
            f"imported for them: {missing_accounts}"
        )

    count = len(unique_clients)
    if count > 0:
        logger.info(
            f"Successfully updated transaction information for {count} client record(s)!"
        )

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


def _validate_registry_links(client: Client):
    if not client.client_id:
        # Not broker linked yet - nothing to validate
        return

    with requests.Session() as session:
        api_client = RegistryClient(session=session)

        linked_account_results = api_client.request(
            "GET", f"/security_holders/{client.client_id}/accounts"
        )

    if linked_account_results["success"] is not True:
        raise ResultError(
            f"Error getting linked accounts for client ID {client.client_id}: "
            f"{linked_account_results['status']} - {linked_account_results['message']}."
        )

    # TODO: Add support for linking multiple Accounts to a Client record?
    if len(linked_account_results["data"]) > 1:
        raise ResultError(
            f"Linking more than one Account to a Client record is not yet supported! Error syncing client ID: "
            f"{client.client_id}."
        )

    linked_account = linked_account_results["data"][0]["id"]
    # 'initial_account' is echo'd by the registry on registration and linked_account should be provided
    # for existing Client accounts.
    if str(client.account_id) != linked_account:
        raise ValidationError(
            _(
                "Registry broker link mismatch detected between account IDs for client ID "
                "'%(client_id)s'. Broker: %(broker_acc_id)s, registry: %(registry_acc_id)s"
            ),
            code="invalid_registry_links",
            params={
                "client_id": client.client_id,
                "broker_acc_id": client.account_id,
                "registry_acc_id": linked_account,
            },
        )


def _get_pending_client_id(
    broker_registry_id: str, account_id: int
) -> Union[str, None]:
    broker_accounts = _get_accounts_by_broker(
        broker_ids=[broker_registry_id], account_ids=[str(account_id)]
    )[broker_registry_id]

    return broker_accounts[str(account_id)]["security_holder_id"]


# Retry while registry server is available, don't wait more than 30 minutes before retry, timeout after 5 minutes
@dramatiq.actor(
    retry_when=core_utils.is_registry_available,
    max_backoff=1_800_000,
    time_limit=300_000,
)
def sync_registry_client_record(
    id_: int,
    broker_registry_id: str,
    do_create: bool = False,
    force_sync: bool = False,
    new_client_id: str = None,
):
    """
    Update or create a Client record at the registry.

    :param id_: The 'id' of the Client instance to replicate to the registry.
    :param broker_registry_id: The submitting broker's registry ID.
    :param do_create: True if the account is being created for the first time, False if we are syncing an
                      existing account.
    :param force_sync: Force a re-sync of this record even if it has not changed since the previous sync.
    :param new_client_id: The client_id to assign to this client record. Note that this is an optional optimization to
                          prevent another lookup during batch syncs of new client records.
    """
    from ..clients.api.serializers.four_a_x import ClientSerializer4AX

    with Broker.objects.get(registry_id=broker_registry_id):

        # Use `select_related` as we'll want to serialize the entire Client record and related models immediately
        client = Client.objects.select_related().get(id=id_)

        if client.client_id and new_client_id and new_client_id != client.client_id:
            raise ResultError(
                f"Cannot change existing client ID '{client.client_id}' to '{new_client_id}'!"
            )

        new_client_id = new_client_id or client.client_id

        if not force_sync and not _sync_required(client):
            # Nothing to do
            return

        params = ClientSerializer4AX(client).flat_data
        params["firm_id"] = broker_registry_id

        with requests.Session() as session:
            api_client = RegistryClient(session=session)
            if do_create:
                # Create new client record in registry
                if "id" in params:
                    raise ResultError(
                        f"Creating a security holder with pre-assigned ID '{params['id']}' is not allowed!"
                    )
                update_create_results = api_client.request(
                    "POST", "/security_holders", content=params
                )

                if update_create_results["success"] is not True:
                    if (
                        update_create_results["message"]
                        == "Security holder with current credentials already exists"
                    ):
                        # A previous Dramatiq actor must have already completed successfully - nothing more to do
                        logger.warning(
                            f"Registry reports that client record for {client} already exists! Skipping create..."
                        )
                        return

                    raise ResultError(
                        f"Error creating registry client record for {client}: "
                        f"{update_create_results['status']} - {update_create_results['message']}."
                    )
            else:
                # Update existing client record in registry.
                if not new_client_id:
                    logger.warning(
                        f"Trying to find security holder ID linked to account ID '{client.account_id}'. "
                        f"This could be really slow if syncing multiple records in batch - consider providing the "
                        f"'new_client_id' parameter instead."
                    )
                    try:
                        new_client_id = _get_pending_client_id(
                            broker_registry_id, client.account_id
                        )
                    except KeyError:
                        # Fall through to 'finally' block below
                        pass
                    finally:
                        if new_client_id is None:
                            logger.warning(
                                f"No client ID allocated to account number '{client.account_id}' yet. "
                                f"Nothing to sync at this time.",
                            )
                            return

                update_create_results = api_client.request(
                    "PATCH", f"/security_holders/{new_client_id}", content=params
                )

                if update_create_results["success"] is not True:
                    raise ResultError(
                        f"Error syncing registry client record for {client}: "
                        f"{update_create_results['status']} - {update_create_results['message']}."
                    )

            # We cannot use the serializer to update the Client record as we need to prevent the 'modified' field
            # from being updated as well (which would otherwise make this Client eligible to be synced again
            # immediately).
            # See Client.has_been_synced for details.
            with transaction.atomic():
                # Obtain a fresh lock on the client.
                client = Client.objects.select_for_update().get(id=client.id)

                if do_create or not (do_create and client.registry_sync_time):
                    # Only update registry sync time if a new client record has been synced successfully,
                    # or a previously synced client was updated successfully.
                    client.registry_sync_time = timezone.now()

                client.client_id = new_client_id

                # Update registry approval status.
                client.registry_status = update_create_results["data"]["status"]

                # Save only specific fields so that we do not change 'modified' timestamp again.
                client.save(
                    update_fields=[
                        "client_id",
                        "registry_sync_time",
                        "registry_status",
                    ], system_modified=True
                )

            logger.info(
                f"Updated registry client record for security holder ID: "
                f"{client.client_id}, account ID: {client.account_id}, and firm ID: {broker_registry_id}."
            )

            _validate_registry_links(client)


# Retry while registry server is available, don't wait more than 30 minutes before retry, timeout after 5 minutes
@dramatiq.actor(
    retry_when=core_utils.is_registry_available,
    max_backoff=1_800_000,
    time_limit=300_000,
)
def sync_pending_clients(
    *, broker_ids: List[str] = None, account_ids: List[str] = None
) -> int:
    """
    Sync registry records that are still in a 'Pending' status in case they have since been approved.

    :param broker_ids: The registry-assigned broker ID(s) to sync Clients for.
    :param account_ids: The Account ID(s) to sync.
    :return: The number of Clients records that have been processed.
    """
    broker_query_params = {}
    client_query_params = (Q(registry_sync_active=True) & Q(accounts__isnull=False)) & (
        Q(
            registry_status__in=[
                Client.REGISTRY_STATUS_CHOICES.pending,
                Client.REGISTRY_STATUS_CHOICES.duplicate,
            ]
        )
        | Q(client_id__isnull=True)
    )

    if broker_ids:
        broker_query_params["registry_id__in"] = broker_ids

    if account_ids:
        client_query_params = client_query_params & Q(accounts__id__in=account_ids)

    broker_accounts = _get_accounts_by_broker(
        broker_ids=broker_ids, account_ids=account_ids
    )

    count = 0

    for broker in Broker.objects.filter(**broker_query_params):
        with broker:
            # Activate each broker in turn so that we perform the query on the correct DB schema
            pending_clients = Client.objects.filter(client_query_params)
            for client in pending_clients:
                try:
                    sync_registry_client_record.send_with_options(
                        args=(
                            client.id,
                            broker.registry_id,
                        ),
                        kwargs={
                            "force_sync": True,
                            "new_client_id": broker_accounts[broker.registry_id][
                                str(client.account_id)
                            ]["security_holder_id"],
                        },
                    )
                    count += 1
                except KeyError:
                    # Security holder ID not assigned yet - skip
                    logger.info(
                        f"No security holder ID for account {client.account_id} yet - skipping sync...."
                    )
                    pass

    return count


# Retry while market is open, don't wait more than 30 minutes before retry, timeout after 5 minutes
@dramatiq.actor(
    retry_when=core_utils.is_market_open, max_backoff=1_800_000, time_limit=300_000
)
def submit_cash_instruction(instruction_id: int, broker_registry_id: str):
    """
    Submit a new cash instruction to the registry.

    :param instruction_id: The 'id' of the CashInstruction instance to submit to the registry.
    :param broker_registry_id: The submitting broker's registry ID.
    """

    from ..clients.api.serializers.four_a_x import CashInstructionSerializer4AX

    with Broker.objects.get(registry_id=broker_registry_id):

        instruction = CashInstruction.objects.get(id=instruction_id)
        if instruction.status not in [
            CashInstruction.STATUS_CHOICES.pending,
            CashInstruction.STATUS_CHOICES.failed,
        ]:
            # Only try submitting the instruction if it has not been submitted before (i.e. it is 'pending') or
            # a previous attempt failed. Nothing to do.
            return

        if instruction.type == CashInstruction.TYPE_CHOICES.deposit:
            url = "transactions/deposits"
        else:
            url = "transactions/withdrawals"

        with requests.Session() as session:
            api_client = RegistryClient(session=session)

            params = CashInstructionSerializer4AX().to_representation(instruction)

            logger.info(f"Submitting cash instruction '{instruction_id}'...")
            results = api_client.request("POST", url, params)

        localtime = timezone.localtime()
        logger.info("Validating cash instruction response...")

        if results["success"] is True:
            if len(results["data"]["items"]) != 1:
                # Validation check: 4AX does not currently support multiple items per instruction.
                raise ResultError(
                    "Having multiple items per cash instruction is not currently supported: "
                    f"{results['data']}. Instruction ID: {instruction.id}."
                )

            status_code = results["data"]["status"]
            if status_code != 0:  # Must be in 'pending' status
                raise ResultError(
                    f"Registry returned unexpected status code '{status_code}' while submitting a new "
                    f"CashInstruction: {results['data']}. Instruction ID: {instruction.id}."
                )

            try:
                serializer = CashInstructionSerializer4AX(
                    instruction, data=results["data"]
                )
                serializer.is_valid(raise_exception=True)

            except DRFValidationError as e:
                logger.error(
                    f"Error trying to serialize CashInstruction '{instruction.id}': {e}.",
                    extra={"instruction": results["data"]},
                )
                raise e

            with transaction.atomic():
                # Acquire lock for update
                logger.info(
                    "Cash instruction submitted successfully, updating DB instance..."
                )
                instruction = CashInstruction.objects.select_for_update(
                    of=("self",)
                ).get(id=instruction.id)
                instruction.registry_id = serializer.validated_data["registry_id"]
                instruction.status = CashInstruction.STATUS_CHOICES.processed
                instruction.status_message = (
                    f"Successfully processed by registry at {localtime:%H:%M:%S} "
                    f"on {localtime:%Y-%m-%d}."
                )

                # Save only specific fields so that we do not change 'modified' timestamp again.
                instruction.save(
                    update_fields=["registry_id", "status", "status_message"], system_modified=True
                )

                return  # Success, return to avoid catch-all exception below

        else:
            # Failed
            with transaction.atomic():
                # Acquire lock for update
                logger.info(
                    f"Cash instruction submission failed with '{results['message']}', updating DB instance..."
                )
                instruction = CashInstruction.objects.select_for_update(
                    of=("self",)
                ).get(id=instruction.id)
                instruction.status = CashInstruction.STATUS_CHOICES.failed
                instruction.status_message = (
                    f"Processing failed at {localtime:%H:%M:%S}"
                    f" on {localtime:%Y-%m-%d}: {results['message']}."
                )
                # Save only specific fields so that we do not change 'modified' timestamp again.
                instruction.save(update_fields=["status", "status_message"], system_modified=True)

        # We need the 'atomic' block to complete successfully so that status changes can be committed.with Broker.objects.get(registry_id=broker_registry_id):

        instruction = CashInstruction.objects.get(id=instruction_id)
        if instruction.status not in [
            CashInstruction.STATUS_CHOICES.pending,
            CashInstruction.STATUS_CHOICES.failed,
        ]:
            # Only try submitting the instruction if it has not been submitted before (i.e. it is 'pending') or
            # a previous attempt failed. Nothing to do.
            return

        if instruction.type == CashInstruction.TYPE_CHOICES.deposit:
            url = "transactions/deposits"
        else:
            url = "transactions/withdrawals"

        with requests.Session() as session:
            api_client = RegistryClient(session=session)

            params = CashInstructionSerializer4AX().to_representation(instruction)

            logger.info(f"Submitting cash instruction '{instruction_id}'...")
            results = api_client.request("POST", url, params)

        localtime = timezone.localtime()
        logger.info("Validating cash instruction response...")

        if results["success"] is True:
            if len(results["data"]["items"]) != 1:
                # Validation check: 4AX does not currently support multiple items per instruction.
                raise ResultError(
                    "Having multiple items per cash instruction is not currently supported: "
                    f"{results['data']}. Instruction ID: {instruction.id}."
                )

            status_code = results["data"]["status"]
            if status_code != 0:  # Must be in 'pending' status
                raise ResultError(
                    f"Registry returned unexpected status code '{status_code}' while submitting a new "
                    f"CashInstruction: {results['data']}. Instruction ID: {instruction.id}."
                )

            try:
                serializer = CashInstructionSerializer4AX(
                    instruction, data=results["data"]
                )
                serializer.is_valid(raise_exception=True)

            except DRFValidationError as e:
                logger.error(
                    f"Error trying to serialize CashInstruction '{instruction.id}': {e}.",
                    extra={"instruction": results["data"]},
                )
                raise e

            with transaction.atomic():
                # Acquire lock for update
                logger.info(
                    "Cash instruction submitted successfully, updating DB instance..."
                )
                instruction = CashInstruction.objects.select_for_update(
                    of=("self",)
                ).get(id=instruction.id)
                instruction.registry_id = serializer.validated_data["registry_id"]
                instruction.status = CashInstruction.STATUS_CHOICES.processed
                instruction.status_message = (
                    f"Successfully processed by registry at {localtime:%H:%M:%S} "
                    f"on {localtime:%Y-%m-%d}."
                )

                # Save only specific fields so that we do not change 'modified' timestamp again.
                instruction.save(
                    update_fields=["registry_id", "status", "status_message"], system_modified=True
                )

                return  # Success, return to avoid catch-all exception below

        else:
            # Failed
            with transaction.atomic():
                # Acquire lock for update
                logger.info(
                    f"Cash instruction submission failed with '{results['message']}', updating DB instance..."
                )
                instruction = CashInstruction.objects.select_for_update(
                    of=("self",)
                ).get(id=instruction.id)
                instruction.status = CashInstruction.STATUS_CHOICES.failed
                instruction.status_message = (
                    f"Processing failed at {localtime:%H:%M:%S}"
                    f" on {localtime:%Y-%m-%d}: {results['message']}."
                )
                # Save only specific fields so that we do not change 'modified' timestamp again.
                instruction.save(update_fields=["status", "status_message"], system_modified=True)

        # We need the 'atomic' block to complete successfully so that status changes can be committed.
        # But we still want the Dramatiq task to fail so that it can be re-tried. So raise exception.
        raise ResultError(
            f"Processing of cash instruction '{instruction}' failed: "
            f"{results['message']}. Instruction ID #: {instruction_id}."
        )

        # But we still want the Dramatiq task to fail so that it can be re-tried. So raise exception.
        raise ResultError(
            f"Processing of cash instruction '{instruction}' failed: "
            f"{results['message']}. Instruction ID #: {instruction_id}."
        )


# Retry while registry server is available, don't wait more than 30 minutes before retry, timeout after 10 minutes
@dramatiq.actor(retry_when=_is_online, max_backoff=1_800_000, time_limit=600_000)
def get_registry_records(*args, **kwargs):
    # WORKAROUND: For some reason Dramatiq's pipeline features do not seem to work if the pipeline is run from
    # (a) another actor or (b) an APScheduler job.
    #
    # This actor is just a wrapper that runs the other actors sequentially instead :(
    # See: https://dramatiq.io/cookbook.html#pipelines
    #
    # Chain actors together, running them in a predictable sequence.
    # pipe = pipeline(
    #     [
    #         registry_tasks.get_accounts.message_with_options(pipe_ignore=True),
    #         registry_tasks.get_positions.message_with_options(pipe_ignore=True),
    #         registry_tasks.get_transactions.message_with_options(pipe_ignore=True),
    #     ]
    # )
    #
    # pipe.run()

    get_accounts(*args, **kwargs)
    get_positions(*args, **kwargs)
    get_encumbrances(*args, **kwargs)
    get_transactions(*args, **kwargs)
