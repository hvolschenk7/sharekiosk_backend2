import dramatiq
import logging

from sharekiosk_backend.paysoft.api.client import PaysoftClient


logger = logging.getLogger(__name__)


@dramatiq.actor(max_retries=3)
def send_bank_account_verification(bank_account_verification_details: dict):

    paysoft_cli = PaysoftClient()
    logger.info(f"Sending bank account_verification for reference {bank_account_verification_details['reference']}")
    results = paysoft_cli.send_verification_request(bank_account_verification_details)

