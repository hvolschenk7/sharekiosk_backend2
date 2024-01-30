from django.db import models

from django.utils.translation import ugettext_lazy as _

from model_utils.models import TimeStampedModel
from model_utils import Choices


class Onboarding(TimeStampedModel):
    """
    A model for storing the initial details for a client onboarding journey.
    """
    SECURITY_QUESTIONS = Choices(
        "What city were you born in?",
        "What is the name of your first pet?",
        "What is the make of your first car?",
        "What is your favourite sport?",
        "What is your mother's maiden name?",
    )

    STATUS_CHOICES = Choices(
        (0, 'new', _('New')),
        (1, 'review', _('Review')),
        (2, 'accepted', _('Accepted')),
        (3, 'rejected', _('Rejected')),
    )

    applicant_id = models.CharField(
        _("Applicant ID"),
        max_length=255,
        null=True,
        blank=True,
        help_text=_(
            "Required. This is the applicant identifier retrieved from Sumsub. "
        ),
    )
    status = models.IntegerField(
        _("Status"),
        choices=STATUS_CHOICES,
        default=0,
        help_text=_("On-boarding Status. Defaults to New"),
    )
    synced = models.BooleanField(
        _("Synced"),
        default=False,
        help_text=_("This is a field to check if the record is synced with Sumsub.")
    )
    sync_error = models.CharField(
        _("Sync Error"),
        max_length=255,
        null=True,
        blank=True,
        help_text=_("This is a field to check the error raised on sync with Sumsub.")
    )
    has_sync_error = models.BooleanField(
        _("Has Sync Error"),
        default=False,
        help_text=_("This is a field a field to record the sync with Sumsub.")
    )
    username = models.CharField(
        _("username"),
        max_length=255,
        unique=True,
        help_text=_(
            "Required. This is the applicant username retrieved from Sumsub."
        ),
    )
    email = models.EmailField(
        _("email address"),
        help_text=_(
            "Required. Used for all email communication originating from the system."
        ),
    )
    security_question = models.CharField(
        _("security question"),
        choices=SECURITY_QUESTIONS,
        max_length=255,
        blank=True,
        null=True,
        help_text=_("Used to verify user identity."),
    )
    security_answer = models.CharField(
        _("security answer"),
        max_length=255,
        blank=True,
        null=True,
        help_text=_(
            "The answer should only be known to the owner of this user account."
        ),
    )
    client_created = models.BooleanField(
        _("Client Created"),
        default=False,
        help_text=_("This is a field to know if the record was successfully created on A-Trade platform")
    )
    client_created_error = models.CharField(
        _("Client Created Error"),
        max_length=255,
        null=True,
        blank=True,
        help_text=_("Client Created Error")
    )

    def __str__(self):
        """
        Returns: The username of the client.
        -------

        """
        return self.username
