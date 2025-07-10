from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils.encoding import force_str as force_text
from django_currentuser.middleware import get_current_authenticated_user
from django.utils.translation import gettext_lazy as _
from sharekiosk_backend.auth.utils import get_system_user

from ..clients.models import (
    Client,
    JuristicPersonModel,
    Individual,
    Company,
    Trust,
    Contact,
    AddressModel,
    PostalAddress,
    ResidentialAddress,
    BankAccount,
    AlternateContact,
    CashInstruction,
    Document,
    MarketOrder,
)
from ..users.models import User
from ..comments.models import WorkflowComment
from ..core.fields import AuditedModelFieldTracker


@receiver(post_save, sender=User)
@receiver(post_save, sender=Client)
@receiver(post_save, sender=JuristicPersonModel)
@receiver(post_save, sender=Individual)
@receiver(post_save, sender=Company)
@receiver(post_save, sender=Trust)
@receiver(post_save, sender=Contact)
@receiver(post_save, sender=AddressModel)
@receiver(post_save, sender=PostalAddress)
@receiver(post_save, sender=ResidentialAddress)
@receiver(post_save, sender=BankAccount)
@receiver(post_save, sender=AlternateContact)
@receiver(post_save, sender=CashInstruction)
@receiver(post_save, sender=Document)
@receiver(post_save, sender=MarketOrder)
def log_changes(sender, instance, **kwargs):
    """
    Log all changes that are made to the relevant sender model instances.

    :param sender: The model that the 'post_save' signal listener was emitted for.
    :param instance: The instance object of the model that was saved.
    :param kwargs: Any additional keyword arguments (allows for future expansion).
    :return: None.
    """

    # Models for which this post_save receiver has been registered must have a model_utils.FieldTracker field.
    # Will raise an exception if this is not the case.
    tracker = getattr(instance, AuditedModelFieldTracker.FIELD_NAME)

    changed_fields = tracker.changed()
    if len(changed_fields) == 0 or (
        "created" in changed_fields and changed_fields["created"] is None
    ):
        # No changes or new instance was created - don't log
        return

    # 'created' field not present, so must be an update to an existing record
    ignore_changes = [
        "modified",
        "modified_by_id",
    ]  # Don't log changes to these fields.

    logged_changes = {}
    for field, old_value in changed_fields.items():
        if field in ignore_changes:
            continue

        model_field = instance._meta.get_field(field)
        if model_field.choices:
            try:
                old_value = model_field.choices[old_value]
            except KeyError:
                # Old value was either null or not valid - use as-is
                pass
            except AttributeError:
                # Choices for django-countries are stored in a 'Countries' object instead of
                # dict - try to convert it.
                old_value = dict(model_field.choices)[old_value]
            except TypeError:
                # Solve issue in Django update where choices are now list hence require a different approach in
                # accessing
                old_value = dict(model_field.choices).get(old_value)
            new_value = getattr(instance, f"get_{field}_display")()
        else:
            new_value = getattr(instance, field)

        logged_changes[field] = (old_value, new_value)

    if len(logged_changes) > 0:

        instance_name = force_text(sender._meta.verbose_name).lower()
        change_log = (
            f"Modified {instance_name} details for record '{str(instance)}'\n\n"
        )

        for field, values in logged_changes.items():
            if field == "password":
                change_log += f"{_('Changed password')}\n"
                continue

            change_log += (
                f"'{field.capitalize()}' from '{values[0]}' to '{values[1]}'\n"
            )
        
        current_user = get_current_authenticated_user()
        if current_user is None:
            if hasattr(instance, "system_modified"):
                if instance.system_modified is True:
                    current_user = get_system_user()
                else:
                    pass
            else:
                return
        
        WorkflowComment.log_workflow_comment(
            current_user, instance, change_log
        )
