import dramatiq
import logging
from django.db import transaction
from django.core.exceptions import ObjectDoesNotExist
from django.utils import timezone
from django.conf import settings as django_settings

from sharekiosk_backend.auth.utils import get_system_user
from sharekiosk_backend.paysoft.api.client import PaysoftClient
from sharekiosk_backend.paysoft.utils import (parse_bank_verification,
                                              parse_bank_verification_callback, build_verification_result_dict)
from sharekiosk_backend.paysoft.models import BankAccountVerificationResult

logger = logging.getLogger(__name__)


def get_mandatory_verification_ids():
    return [int(value) for value in django_settings.PAYSOFT_VERIFICATION_FLAGS_IDS.split(',')]


def validate_verification_flags(verification_flags):
    """
    Validates the received verification flags to ensure that we are checking for specific verification options that
    need to be returned as Y.
    Paysoft returns a list of flags that tells us if the account passes specific checks. Please check documentation on
    https://docs.paysoft.co.za/ and realtime bank verification section.
    Parameters
    ----------
    verification_flags

    Returns
    -------
    True or False
    """
    if verification_flags is None:
        return False
    return all(len(verification_flags) >= position and
               verification_flags[position - 1] == "Y" for position in get_mandatory_verification_ids())


def get_validation_rejection_reason(verification_flags, result_text):
    if verification_flags is None:
        return result_text
    if len(verification_flags) == 1:
        return str(result_text) if result_text else None
    verification_flags_fail_positions = []
    for i, ch in enumerate(verification_flags):
        if ch == "N" or ch.strip() == "":
            verification_flags_fail_positions.append(i+1)
    verification_ids = get_mandatory_verification_ids()

    verification_ids_ = [verification_id for verification_id in verification_ids
                         if verification_id in verification_flags_fail_positions]
    result_text_list = [value.strip() for value in result_text.replace('&', ',').split(',') if value.strip()]
    result_text_val = [result_text_list[pos - 1] for pos in verification_ids_ if
                       0 < pos <= len(result_text_list)]
    return ",".join(str(text) for text in result_text_val)


def _update_bank_account_verification(bank_account_verification, result_data, from_callback=False):
    """
    Updates BankAccountVerification and BankAccount based on verification results.
    """
    from sharekiosk_backend.clients.models import BankAccountVerification, BankAccount

    bank_account = bank_account_verification.bank_account

    result_code = result_data.get("result_code")
    result_message = result_data.get("result_message")
    realtime_text = result_data.get("realtime_result_text")

    cdv_result_raw = result_data.get("cdv_result_result")

    cdv_result = cdv_result_raw.strip().lower() if cdv_result_raw else ""

    flags = result_data.get("flags", "")
    flags_stripped = flags.strip() if flags else None

    new_status = None
    rejection_reason = None

    if result_code is not None and result_message is not None:
        if result_code.strip().lower() == "error":
            cdv_result_message = result_data.get('cdv_result_message', None)
            new_status = BankAccountVerification.STATUS_CHOICES.rejected
            if cdv_result_message is None:
                rejection_reason = result_message
            else:
                rejection_reason = cdv_result_message

    elif result_code is not None:
        if cdv_result == "valid" or (cdv_result == "" and from_callback):
            if not flags_stripped:
                new_status = BankAccountVerification.STATUS_CHOICES.rejected
                rejection_reason = realtime_text

            elif flags_stripped == "N":
                new_status = BankAccountVerification.STATUS_CHOICES.rejected
                rejection_reason = get_validation_rejection_reason(flags_stripped, realtime_text)

            elif validate_verification_flags(flags_stripped):
                new_status = BankAccountVerification.STATUS_CHOICES.approved

            else:
                new_status = BankAccountVerification.STATUS_CHOICES.rejected
                rejection_reason = get_validation_rejection_reason(flags_stripped, realtime_text)

        else:
            new_status = BankAccountVerification.STATUS_CHOICES.rejected
            rejection_reason = get_validation_rejection_reason(flags_stripped, realtime_text)

    if new_status:
        current_time = timezone.now()

        with transaction.atomic():
            bank_account_verification.status = new_status
            bank_account_verification.verified_at = current_time
            bank_account_verification.system_user_modified = True
            if rejection_reason:
                bank_account_verification.rejected_reason = rejection_reason

            bank_account_verification._history_user = get_system_user()
            bank_account_verification._change_reason = "Record updated from _update_bankaccount_verification"
            bank_account_verification.save(update_fields=["verified_at", "status",
                                                          "rejected_reason"])

            bank_account.last_verified_at = current_time
            bank_account.last_verified_status = (
                BankAccount.STATUS_CHOICES.approved
                if new_status == BankAccountVerification.STATUS_CHOICES.approved
                else BankAccount.STATUS_CHOICES.rejected
            )
            bank_account.system_user_modified = True

            if rejection_reason:
                bank_account.last_rejected_reason = rejection_reason

            bank_account_verification._history_user = get_system_user()
            bank_account_verification._change_reason = "Record updated from _update_bankaccount_verification"
            bank_account.save(update_fields=["last_verified_at", "last_verified_status",
                                             "last_rejected_reason"])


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
            with transaction.atomic():
                defaults = {
                        **bank_account_verification_results,
                        "retrieved_at": localtime,
                        "raw_response": result_xml
                    }

                try:
                    obj = BankAccountVerificationResult.objects.get(bank_account_verification=bank_account_verification)
                    created = False
                except BankAccountVerificationResult.DoesNotExist:
                    obj = BankAccountVerificationResult(bank_account_verification=bank_account_verification)
                    created = True

                for field, value in defaults.items():
                    setattr(obj, field, value)

                obj._history_user = get_system_user()
                obj._change_reason = (
                    "Record created from _save_verification_result"
                    if created else
                    "Record updated from _save_verification_result"
                )
                obj.save()

                _update_bank_account_verification(
                    bank_account_verification,
                    bank_account_verification_results,
                    from_callback=from_callback
                )
                return True
        except Exception as e:
            logger.exception(f"Bank account verification results with {ref} saving failed! with error {e}")
            return False


@dramatiq.actor(max_retries=3)
def send_bank_account_verification(bank_account_verification_details: dict):
    from sharekiosk_backend.clients.models import BankAccountVerification, BankAccount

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
            bank_account_verification._history_user = get_system_user()
            bank_account_verification._change_reason = "Record updated from send bank account verification"
            bank_account_verification.save(update_fields=["submitted", "submitted_at"])
            bank_account = bank_account_verification.bank_account
            bank_account.last_verified_status = BankAccount.STATUS_CHOICES.submitted
            bank_account._history_user = get_system_user()
            bank_account._change_reason = "Record updated from send bank account verification"
            bank_account.save(update_fields=["last_verified_status"])
        except Exception as e:
            logger.error(f"Error in updating bank account verification with reference {reference} with error {e}")
            pass
        result = _save_verification_result(bank_account_verification, response.text)
        if result:
            logger.info(f"Bank account verification with {reference} successfully updated!")
        else:
            logger.error(f"Error in sending bank account verification with reference {reference}")
    else:
        logger.error(f"Error in sending bank account verification with reference {reference}")
