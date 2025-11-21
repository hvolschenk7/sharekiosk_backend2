import dramatiq
import logging
from django.utils import timezone

from sharekiosk_backend.paysoft.api.client import PaysoftClient
from sharekiosk_backend.paysoft.utils import (parse_bank_verification,
                                              parse_bank_verification_callback, build_verification_result_dict)
from sharekiosk_backend.paysoft.models import BankAccountVerificationResult

logger = logging.getLogger(__name__)


def _update_bank_account_verification(bank_account_verification, bank_account_verification_result):
    from sharekiosk_backend.clients.models import BankAccountVerification, BankAccount

    result_code = bank_account_verification_result.get("result_code", None)
    result_message = bank_account_verification_result.get("result_message", None)

    bank_account = bank_account_verification.bank_account

    # if result_message is None then it means there was no error
    if result_code is not None and result_message is None:
        # Check for cdv result being valid
        cdv_result = bank_account_verification_result.get("cdv_result_result", None)
        if cdv_result and cdv_result.strip().lower() == "valid":
            verification_flags = bank_account_verification_result.get("flags")
            verification_flags_stripped = verification_flags.strip()
            if (verification_flags_stripped == "N" or
                    verification_flags_stripped == "" or verification_flags_stripped is None):  # A/c does not exist
                bank_account_verification.status = BankAccountVerification.STATUS_CHOICES.rejected
                bank_account_verification.verified_at = timezone.now()
                bank_account.last_verified_at = timezone.now()
                bank_account.last_verified_status = BankAccount.STATUS_CHOICES.rejected
            elif verification_flags_stripped == "YYNYYYYNYYN":
                bank_account_verification.status = BankAccountVerification.STATUS_CHOICES.approved
                bank_account_verification.verified_at = timezone.now()
                bank_account.last_verified_at = timezone.now()
                bank_account.last_verified_status = BankAccount.STATUS_CHOICES.approved
            else:
                bank_account_verification.status = BankAccountVerification.STATUS_CHOICES.rejected
                bank_account_verification.verified_at = timezone.now()
                bank_account.last_verified_at = timezone.now()
                bank_account.last_verified_status = BankAccount.STATUS_CHOICES.rejected
        elif cdv_result and cdv_result.strip().lower() != "valid":
            bank_account_verification.status = BankAccountVerification.STATUS_CHOICES.rejected
            bank_account_verification.verified_at = timezone.now()
            bank_account.last_verified_at = timezone.now()
            bank_account.last_verified_status = BankAccount.STATUS_CHOICES.rejected
        bank_account_verification.save(update_fields=["verified_at", "status"])
        bank_account.save(update_fields=["last_verified_at", "last_verified_status"])

    if result_code is not None and result_message is not None:
        if result_code.strip().lower() == "error":
            bank_account_verification.status = BankAccountVerification.STATUS_CHOICES.rejected
            bank_account_verification.verified_at = timezone.now()
            bank_account.last_verified_at = timezone.now()
            bank_account.last_verified_status = BankAccount.STATUS_CHOICES.rejected
        bank_account_verification.save(update_fields=["verified_at", "status"])
        bank_account.save(update_fields=["last_verified_at", "last_verified_status"])


def _save_verification_result(bank_account_verification, result_xml, from_callback=False):
    if from_callback:
        parsed_result = parse_bank_verification_callback(result_xml)
    else:
        parsed_result = parse_bank_verification(result_xml)
    ref = bank_account_verification.reference if bank_account_verification.reference else None
    localtime = timezone.now()

    if parsed_result:
        bank_account_verification_results = build_verification_result_dict(parsed_result)
        try:
            BankAccountVerificationResult.objects.update_or_create(
                bank_account_verification=bank_account_verification,
                defaults={
                    **bank_account_verification_results,
                    "retrieved_at": localtime,
                    "raw_response": result_xml
                },
                system_user_modified=True
            )
            _update_bank_account_verification(bank_account_verification, bank_account_verification_results)
            return True
        except Exception as e:
            logger.exception(f"Bank account verification results with {ref} saving failed! with error {e}")
            return False


# @dramatiq.actor(max_retries=3)
def send_bank_account_verification(bank_account_verification_details: dict):
    from sharekiosk_backend.clients.models import BankAccountVerification

    paysoft_cli = PaysoftClient()
    reference = bank_account_verification_details.get('reference')
    logger.info(f"Sending bank account_verification for reference {reference}")
    response = paysoft_cli.send_verification_request(bank_account_verification_details)
    if response.status_code == 200:
        bank_account_verification = BankAccountVerification.objects.get(
            reference=reference
        )
        localtime = timezone.now()
        try:
            bank_account_verification.submitted = True
            bank_account_verification.submitted_at = localtime
            bank_account_verification.save(update_fields=["submitted", "submitted_at"])
        except Exception as e:
            logger.error(f"Error in updating bank account verification with reference {reference} with error {e}")
            pass
        result = _save_verification_result(bank_account_verification, response.text)
        if result:
            logger.info(f"Bank account verification with {reference}successfully updated!")
        else:
            logger.error(f"Error in sending bank account verification with reference {reference}")
    else:
        logger.error(f"Error in sending bank account verification with reference {reference}")
