import logging
from django.dispatch import receiver
from django.db.models import Q
from django.db.models.signals import pre_save, post_save

from sharekiosk_backend.auth.utils import get_system_user

from sharekiosk_backend.clients.models import MarketOrder, BankAccount, BankAccountVerification, Client

logger = logging.getLogger(__name__)


@receiver(pre_save, sender=MarketOrder)
def inject_system_user_modified(sender, instance, **kwargs):
    if instance.system_user_modified:
        instance._history_user = get_system_user()
        instance._change_reason = f"Record modified / created by {instance._history_user}"


@receiver(post_save, sender=MarketOrder)
def reset_system_user_modified(sender, instance, **kwargs):
    if instance.system_user_modified:
        sender.objects.filter(pk=instance.pk).update(system_user_modified=False)


@receiver(post_save, sender=BankAccount)
def create_bank_verification(sender, instance, created, **kwargs):
    if created:
        if not BankAccountVerification.objects.filter(bank_account=instance).exists():
            try:
                bank_account_verification = {
                    "bank_account": instance.bank_account,
                    "bank_name": instance.bank_name,
                    "account_number": instance.account_number,
                    "system_user_modified": True
                }
                BankAccountVerification.objects.create(**bank_account_verification)
            except Exception as e:
                logger.error(f"Bank Account verification creation failed for Bank Account with "
                             f"Bank Account id {instance.id} with exception {e}")
        else:
            logger.error(f"Bank Account verification creation failed for Bank Account with reason"
                         f"- Existing Bank Account details present.")
    if instance.re_verify:
        instance.last_verified_at = None
        instance.last_verified_status = None
        try:
            bank_account_verification = {
                "bank_account": instance,
                "bank_name": instance.bank_name,
                "account_number": instance.account_number,
                "system_user_modified": True
            }
            BankAccountVerification.objects.create(**bank_account_verification)
            instance.re_verify = False
            instance.save()
        except Exception as e:
            logger.error(f"Bank Account verification creation failed for Bank Account with "
                         f"Bank Account id {instance.id} with exception {e}")

