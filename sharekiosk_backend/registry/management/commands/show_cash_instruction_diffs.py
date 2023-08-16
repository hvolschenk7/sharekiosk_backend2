import itertools
import logging
from collections import defaultdict

import requests

from decimal import Decimal

from sharekiosk_backend.clients.models import CashInstruction
from sharekiosk_backend.core import utils
from .base import RegistryTaskCommand
from ...api.client import RegistryClient

logger = logging.getLogger(__name__)


def show_cash_instruction_diffs(*args):
    """
    Shows differences between local CashInstructions and instructions in the 4AX registry.
    """
    with requests.Session() as session:
        api_client = RegistryClient(session=session)

        reg_instructions = {}
        for type_ in ["deposits", "withdrawals"]:
            logger.info(f"Getting list of {type_[:-1]} instructions...")
            results = api_client.request("GET", f"transactions/{type_}")

            if results["success"] is not True:
                logger.error(
                    f"Error getting instructions: "
                    f"{results['status']} - {results['message']}."
                )

            reg_instructions[type_] = results

    logger.info(
        f"Data received for {len(reg_instructions['deposits']) + len(reg_instructions['withdrawals'])} records."
    )

    instructions = defaultdict(list)

    for instruction in itertools.chain(
        reg_instructions["deposits"]["data"], reg_instructions["withdrawals"]["data"]
    ):
        instructions[instruction["items"][0]["account_id"]].append(instruction)

    account_ids = set(instructions.keys())
    existing_instructions = set(
        CashInstruction.objects.values_list("account_id", flat=True)
    )

    missing_local_instructions = list(account_ids - existing_instructions)
    missing_registry_instructions = list(existing_instructions - account_ids)

    logger.info(
        "The following cash instructions exist in ShareKiosk, but not in the 4AX registry:"
    )
    for instruction in CashInstruction.objects.filter(
        account_id__in=missing_registry_instructions
    ):
        logger.info(instruction)

    logger.info(
        "The following cash instructions exist in the 4AX registry, but not in ShareKiosk:"
    )
    for account_id in missing_local_instructions:
        entries = instructions[account_id]
        for entry in entries:
            item = entry["items"][0]
            type_ = "Deposit" if entry["type"] == 0 else "Withdraw"
            logger.info(
                f"{item['id']}: {type_} {utils.render_value(Decimal(item['amount']))} for account {item['account_id']}."
            )


class Command(RegistryTaskCommand):
    """
    Management command for comparing the list of security holders from the 4AX registry with ShareKiosk.
    """

    help = "Compare list of security holders from the 4AX registry."
    task = show_cash_instruction_diffs
