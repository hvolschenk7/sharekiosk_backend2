from django.conf import settings
from django.db import models
from django_currentuser.middleware import get_current_authenticated_user
from django.utils.translation import gettext_lazy as _
from model_utils import FieldTracker
from ..auth.utils import get_system_user

class AutoCreatedByField(models.ForeignKey):
    """
    A ForeignKey field that automatically populates itself at
    object creation with the user that created this object.

    By default, sets editable=False, created_by=get_current_authenticated_user.

    """

    # https://docs.djangoproject.com/en/dev/topics/db/models/#be-careful-with-related-name-and-related-query-name
    def __init__(
        self,
        to=None,
        on_delete=models.PROTECT,
        related_name="created_%(class)ss",
        related_query_name=None,
        limit_choices_to=None,
        parent_link=False,
        to_field=None,
        db_constraint=True,
        **kwargs
    ):
        to = to if to is not None else settings.AUTH_USER_MODEL
        kwargs.setdefault("editable", False)
        kwargs.setdefault("null", True)
        kwargs.setdefault(
            "help_text", _("The user account that was used to create this object.")
        )
        super().__init__(
            to=to,
            on_delete=on_delete,
            related_name=related_name,
            related_query_name=related_query_name,
            limit_choices_to=limit_choices_to,
            parent_link=parent_link,
            to_field=to_field,
            db_constraint=db_constraint,
            **kwargs
        )

    def pre_save(self, model_instance, add):
        if getattr(model_instance, self.attname, None) is None:
            # First time this model is being saved, set created_by
            current_user = get_current_authenticated_user()
            if current_user is None:
                value = None
            else:
                value = current_user.id
            setattr(model_instance, self.attname, value)
            return value

        # Model has been saved before - use current value
        return super().pre_save(model_instance, add)


class AutoLastModifiedByField(models.ForeignKey):
    """
    A ForeignKey field that updates itself on each save() of the model.

    By default, sets editable=False and modified_by=get_current_authenticated_user.

    """

    def __init__(
        self,
        to=None,
        on_delete=models.PROTECT,
        related_name="modified_%(class)ss",
        related_query_name=None,
        limit_choices_to=None,
        parent_link=False,
        to_field=None,
        db_constraint=True,
        **kwargs
    ):
        to = to if to is not None else settings.AUTH_USER_MODEL
        kwargs.setdefault("editable", False)
        kwargs.setdefault("null", True)
        kwargs.setdefault(
            "help_text", _("The user account that was used to modify this record last.")
        )
        super().__init__(
            to=to,
            on_delete=on_delete,
            related_name=related_name,
            related_query_name=related_query_name,
            limit_choices_to=limit_choices_to,
            parent_link=parent_link,
            to_field=to_field,
            db_constraint=db_constraint,
            **kwargs
        )

    def pre_save(self, model_instance, add):
        current_user = get_current_authenticated_user()
        if current_user is None:
            if hasattr(model_instance, "system_modified"):
                if model_instance.system_modified is True:
                    current_user = get_system_user()
                else:
                    pass
            else:
                return  # Cannot determine user - set to 'None' so that the audit trail is explicitly broken

        value = current_user.id
        setattr(model_instance, self.attname, value)

        return super().pre_save(model_instance, add)


class AuditedModelFieldTracker(FieldTracker):
    """
    This is a required field for AuditedModel instances, in order to track field changes.
    """

    FIELD_NAME = "change_tracker"
    pass
