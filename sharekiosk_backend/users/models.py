import unicodedata

from allauth.account.models import EmailAddress
from django.conf import settings
from django.contrib.auth import password_validation
from django.contrib.auth.hashers import (
    check_password,
    is_password_usable,
    make_password,
)
from django.contrib.auth.models import PermissionsMixin, UserManager
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.core.mail import send_mail
from django.db import models
from django.urls import reverse
from django.utils.crypto import salted_hmac
from django.utils.translation import gettext_lazy as _
from model_utils import Choices
from model_utils.models import TimeStampedModel
from simple_history.models import HistoricalRecords
from sundial.fields import TimezoneField
from sundial.zones import COMMON_GROUPED_CHOICES

from sharekiosk_backend.brokers.models import RepresentativeID

from sharekiosk_backend.users.utils import sync_user_email_address_primary
from ..core.fields import AuditedModelFieldTracker
from ..core.models import UUIDModel


# TODO: Revert to standard AbstractBaseUser once https://code.djangoproject.com/ticket/30427#ticket is fixed and released.  # noqa: E501
class SafeAbstractBaseUser(models.Model):
    """
    This is just a copy of the Django standard AbstractBaseUser with a workaround implemented for
    https://github.com/jazzband/django-model-utils/issues/382.
    """

    password = models.CharField(_("password"), max_length=128)
    last_login = models.DateTimeField(_("last login"), blank=True, null=True)

    # is_active = True  <- Breaks django-model-utils. See: https://github.com/jazzband/django-model-utils/issues/382

    REQUIRED_FIELDS = []

    # Stores the raw password if set_password() is called so that it can
    # be passed to password_changed() after the model is saved.
    _password = None

    class Meta:
        abstract = True

    def __str__(self):
        return self.get_username()

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self._password is not None:
            password_validation.password_changed(self._password, self)
            self._password = None

    def get_username(self):
        """Return the username for this User."""
        return getattr(self, self.USERNAME_FIELD)

    def clean(self):
        setattr(self, self.USERNAME_FIELD, self.normalize_username(self.get_username()))

    def natural_key(self):
        return (self.get_username(),)

    @property
    def is_anonymous(self):
        """
        Always return False. This is a way of comparing User objects to
        anonymous users.
        """
        return False

    @property
    def is_authenticated(self):
        """
        Always return True. This is a way to tell if the user has been
        authenticated in templates.
        """
        return True

    def set_password(self, raw_password):
        self.password = make_password(raw_password)
        self._password = raw_password

    def check_password(self, raw_password):
        """
        Return a boolean of whether the raw_password was correct. Handles
        hashing formats behind the scenes.
        """

        def setter(raw_password):
            self.set_password(raw_password)
            # Password hash upgrades shouldn't be considered password changes.
            self._password = None
            self.save(update_fields=["password"])

        return check_password(raw_password, self.password, setter)

    def set_unusable_password(self):
        # Set a value that will never be a valid hash
        self.password = make_password(None)

    def has_usable_password(self):
        """
        Return False if set_unusable_password() has been called for this user.
        """
        return is_password_usable(self.password)

    def get_session_auth_hash(self):
        """
        Return an HMAC of the password field.
        """
        key_salt = "django.contrib.auth.models.AbstractBaseUser.get_session_auth_hash"
        return salted_hmac(key_salt, self.password).hexdigest()

    @classmethod
    def get_email_field_name(cls):
        try:
            return cls.EMAIL_FIELD
        except AttributeError:
            return "email"

    @classmethod
    def normalize_username(cls, username):
        return (
            unicodedata.normalize("NFKC", username)
            if isinstance(username, str)
            else username
        )


class User(TimeStampedModel, SafeAbstractBaseUser, UUIDModel, PermissionsMixin):
    SECURITY_QUESTIONS = Choices(
        "What city were you born in?",
        "What is the name of your first pet?",
        "What is the make of your first car?",
        "What is your favourite sport?",
        "What is your mother's maiden name?",
    )

    username_validator = UnicodeUsernameValidator()

    username = models.CharField(
        _("username"),
        max_length=150,
        unique=True,
        help_text=_(
            "Required. 150 characters or fewer. Letters, digits and @/./+/-/_ only."
        ),
        validators=[username_validator],
        error_messages={"unique": _("A user with that username already exists.")},
    )

    first_name = models.CharField(_("first name"), max_length=30, blank=True)
    last_name = models.CharField(_("last name"), max_length=150, blank=True)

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

    broker_rep_id = models.ForeignKey(
        RepresentativeID,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="users",
        help_text=_(
            "This broker representative ID that has been assigned to this user (staff members only)."
        ),
    )

    force_password_reset = models.BooleanField(
        _("force password reset"),
        default=False,
        blank=True,
        help_text=_(
            "Force a password reset the next time that the user tries to log in."
        ),
    )

    is_staff = models.BooleanField(
        _("staff status"),
        default=False,
        help_text=_("Designates whether the user can log into this admin site."),
    )

    is_active = models.BooleanField(
        _("active"),
        default=True,
        help_text=_(
            "Designates whether this user should be treated as active. "
            "Un-select this instead of deleting accounts."
        ),
    )

    timezone = TimezoneField(
        default=settings.TIME_ZONE,
        choices=COMMON_GROUPED_CHOICES,
        help_text=_(
            "The time zone that the user resides in. Used for "
            "displaying time in local format."
        ),
    )

    change_tracker = AuditedModelFieldTracker()

    history = HistoricalRecords()

    objects = UserManager()

    EMAIL_FIELD = "email"
    USERNAME_FIELD = "username"
    REQUIRED_FIELDS = ["email"]

    class Meta:
        verbose_name = _("user")
        verbose_name_plural = _("users")

        permissions = [("view_explorer_link", "Can view explorer link"),
                       ("view_dashboard_link", "Can view dashboard link")]

    @property
    def is_email_verified(self):
        primary_email = EmailAddress.objects.get_primary(self)
        return primary_email is not None and primary_email.verified

    @property
    def is_broker_representative(self):
        try:
            return self.broker_rep_id.registry_id is not None
        except AttributeError:
            return False

    def get_full_name(self):
        """
        Return the first_name plus the last_name, with a space in between.
        """
        full_name = self.first_name if len(self.first_name) > 0 else ""

        if len(self.last_name) > 0:
            full_name += f" {self.last_name}"

        full_name = full_name.strip()

        if len(full_name) > 0:
            return full_name

        return None

    def get_short_name(self):
        """Return the short name for the user."""
        from sharekiosk_backend.clients.models import JuristicPersonModel
        return (
            self.first_name
            if len(self.first_name) > 0
            else JuristicPersonModel.DEFAULT_NAME
        )

    def clean(self):
        super().clean()
        self.email = type(self).objects.normalize_email(self.email)

    def email_user(self, subject, message, from_email=None, **kwargs):
        """Send an email to this user."""
        send_mail(subject, message, from_email, [self.email], **kwargs)

    def get_absolute_url(self):
        return reverse("users:detail", kwargs={"uuid": self.uuid})

    def save(
        self, force_insert=False, force_update=False, using=None, update_fields=None
    ):

        super().save(
            force_insert=force_insert,
            force_update=force_update,
            using=using,
            update_fields=update_fields,
        )

        changed, email_address = sync_user_email_address_primary(
            self
        )  # Sync django-allauth email address on every save.

        if changed:
            email_address.send_confirmation()  # Ask user to confirm new primary address

        return self


class AccessGroup(models.Model):

    name = models.CharField(
        _("restriction group name"),
        max_length=255,
        help_text="The name of the restriction group."
    )
    description = models.CharField(
        _("restriction group description"),
        max_length=255,
        help_text="The description of the restriction group."
    )
    users = models.ManyToManyField(User, blank=True)

    history = HistoricalRecords(m2m_fields=[users])

    def __str__(self):
        return self.name
