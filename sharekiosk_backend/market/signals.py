from django.dispatch import receiver
from django.db.models.signals import pre_save, post_save

from sharekiosk_backend.auth.utils import get_system_user

from sharekiosk_backend.market.models import (
    SystemUserModified,
    Security,
    SecurityTradingStatus,
    MarketData,
    MarketDataEntry
)
from sharekiosk_backend.market.models_import_conflicts import Fee, ExecutionReport


@receiver(pre_save, sender=Security)
@receiver(pre_save, sender=SecurityTradingStatus)
@receiver(pre_save, sender=MarketDataEntry)
@receiver(pre_save, sender=MarketData)
@receiver(pre_save, sender=Fee)
@receiver(pre_save, sender=ExecutionReport)
def inject_system_user_modified(sender, instance, **kwargs):
    if isinstance(instance, SystemUserModified) and instance.system_user_modified:
        instance._history_user = get_system_user()
        instance._change_reason = f"Record modified / created by {instance._history_user}"


@receiver(post_save, sender=Security)
@receiver(post_save, sender=SecurityTradingStatus)
@receiver(post_save, sender=MarketDataEntry)
@receiver(post_save, sender=MarketData)
@receiver(post_save, sender=Fee)
@receiver(post_save, sender=ExecutionReport)
def reset_system_user_modified(sender, instance, **kwargs):
    if isinstance(instance, SystemUserModified) and instance.system_user_modified:
        sender.objects.filter(pk=instance.pk).update(system_user_modified=False)
