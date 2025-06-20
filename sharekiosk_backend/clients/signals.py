from django.dispatch import receiver
from django.db.models.signals import pre_save, post_save

from sharekiosk_backend.auth.utils import get_system_user

from sharekiosk_backend.clients.models import MarketOrder

@receiver(pre_save, sender=MarketOrder)
def inject_system_user_modified(sender, instance, **kwargs):
    if instance.system_user_modified:
        instance._history_user = get_system_user()
        instance._change_reason = f"Record modified / created by {instance._history_user}"


@receiver(post_save, sender=MarketOrder)
def reset_system_user_modified(sender, instance, **kwargs):
    if instance.system_user_modified:
        sender.objects.filter(pk=instance.pk).update(system_user_modified=False)
