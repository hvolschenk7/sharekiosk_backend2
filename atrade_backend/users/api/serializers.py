from allauth.account.forms import SetPasswordForm
from allauth.account.models import EmailAddress
from django.conf import settings
from django.contrib.auth import authenticate
from rest_auth.models import TokenModel
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from django.utils.translation import ugettext_lazy as _

from ..models import User


class UserSerializerV1(serializers.ModelSerializer):

    active = serializers.BooleanField(source="is_active")

    emailAddress1 = serializers.CharField(source="email")
    portalUserName = serializers.CharField(
        allow_blank=False, required=True, source="username"
    )
    portalPassword = serializers.CharField(source="password", required=False)

    secretQuestion = serializers.CharField(
        source="security_question", allow_null=True, allow_blank=True, required=False
    )
    secretAnswer = serializers.CharField(
        source="security_answer", allow_null=True, allow_blank=True, required=False
    )

    forcePasswordReset = serializers.BooleanField(
        source="force_password_reset", required=False
    )

    class Meta:
        model = User

        fields = (
            "active",
            "emailAddress1",
            "portalUserName",
            "portalPassword",
            "secretQuestion",
            "secretAnswer",
            "forcePasswordReset",
        )

    def validate(self, attrs):

        if settings.ZANIBAL_DATA_SCRAMBLE is True:
            attrs["email"] = "portal@atrade.co.za"
            attrs["password"] = "!Password123#"

        return attrs


class UserSerializerV2(serializers.ModelSerializer):
    class Meta:
        model = User

        fields = (
            "uuid",
            "username",
            "first_name",
            "last_name",
            "email",
            "security_question",
            "security_answer",
            "force_password_reset",
            "is_staff",
            "is_active",
            "last_login",
        )


class LoginSerializerV1(serializers.Serializer):
    """
    Authenticate a user using the username and password provided
    """

    username = serializers.CharField(required=False, allow_blank=True)
    password = serializers.CharField(style={"input_type": "password"})

    def validate(self, attrs):
        """
        The following must be true for a login request to be validated successfully:
            1. username and password is provided and not blank
            2. the user account exists and is active
            3. the user has a verified primary email address
            4. the user account can be authenticated successfully using the credentials provided
        """
        username = attrs.get("username", None)
        password = attrs.get("password", None)

        if not username:
            raise ValidationError(_("Username is required"), code="username_required")

        if not password:
            raise ValidationError(_("Password is required"), code="password_required")

        user = authenticate(username=username, password=password)

        if user is None:
            # Login failed, check if user exists
            try:
                user = User.objects.get(username=username)
                if not user.is_active:
                    raise ValidationError(
                        _("User account is not active."), code="inactive_account"
                    )
            except User.DoesNotExist:
                raise ValidationError(
                    _("User does not exist."), code="invalid_username"
                )
            # User account ok - must be bad password
            raise ValidationError(
                _("Unable to log in with provided credentials."),
                code="invalid_password",
            )

        # If required, is the email verified?
        if "rest_auth.registration" in settings.INSTALLED_APPS:
            from allauth.account import app_settings

            if (
                app_settings.EMAIL_VERIFICATION
                == app_settings.EmailVerificationMethod.MANDATORY
            ):
                email_address = EmailAddress.objects.get_primary(user)

                if email_address is None:
                    raise ValidationError(
                        _("No email address on record for this user."),
                        code="no_registered_email",
                    )
                elif not email_address.verified:
                    raise ValidationError(
                        _(
                            f"Email address {email_address.email} has not been verified. "
                            f"Please check your inbox for the confirmation link."
                        ),
                        code="email_not_verified",
                    )

        attrs["user"] = user

        return attrs


class ChangePasswordSerializerV1(serializers.Serializer):
    """
    Change the password for a user that has already been logged in / authenticated.
    """

    password1 = serializers.CharField(max_length=128)
    password2 = serializers.CharField(max_length=128)

    set_password_form_class = SetPasswordForm  # Use allauth variant

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.request = self.context.get("request")
        self.user = getattr(self.request, "user", None)

    def validate(self, attrs):
        self.set_password_form = self.set_password_form_class(
            user=self.user, data=attrs
        )

        if not self.set_password_form.is_valid():
            raise serializers.ValidationError(self.set_password_form.errors)
        return attrs

    def save(self):
        self.set_password_form.save()

        from django.contrib.auth import update_session_auth_hash

        update_session_auth_hash(self.request, self.user)


class TokenSerializerV1(serializers.ModelSerializer):
    """
    Serializer for Token model - adds additional status information on whether the user account is active and
    whether a password reset has been requested.
    """

    class Meta:
        model = TokenModel
        fields = ("key",)

    def to_representation(self, instance):
        ret = super().to_representation(instance)
        ret["is_active"] = instance.user.is_active
        ret["force_password_reset"] = instance.user.force_password_reset

        return ret
