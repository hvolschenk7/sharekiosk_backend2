from allauth.account import signals
from allauth.account.forms import ChangePasswordForm, UserTokenForm, ResetPasswordKeyForm
from django.contrib.auth import authenticate
from rest_framework import serializers
from rest_framework.authtoken.models import Token
from rest_framework.exceptions import ValidationError
from django.utils.translation import ugettext_lazy as _

from atrade_backend.core.api.serializers import (
    MappedFieldsSerializerMixin,
    FlatJSONSerializer,
)
from atrade_backend.users import utils
from atrade_backend.users.forms import ResetUserPasswordForm
from ..models import User


class UserSerializerV1(
    FlatJSONSerializer, MappedFieldsSerializerMixin, serializers.ModelSerializer
):
    class Meta:
        model = User

        fields = (
            "is_active",
            "email",
            "username",
            "security_question",
            "security_answer",
            "force_password_reset",
        )

        field_mappings = {
            "is_active": "active",
            "email": "emailAddress1",
            "username": "portalUserName",
            "security_question": "secretQuestion",
            "security_answer": "secretAnswer",
            "force_password_reset": "forcePasswordReset",
        }


class UserSerializerV2(FlatJSONSerializer, serializers.ModelSerializer):
    class Meta:
        model = User

        fields = (
            "uuid",
            "username",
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
    Authenticate a user using the username and password provided.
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
        attrs = super().validate(attrs)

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

        utils.check_email_verification_status(user)

        attrs["user"] = user

        return attrs


class ChangePasswordSerializerV1(serializers.Serializer):
    """
    Change the password for a user that has already been logged in / authenticated.

    Uses django-allauth's ChangePasswordForm in the backend for validation and saving changes.
    """

    oldpassword = serializers.CharField(max_length=128)
    password1 = serializers.CharField(max_length=128)
    password2 = serializers.CharField(max_length=128)

    change_password_form_class = ChangePasswordForm  # Use allauth variant

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.request = self.context.get("request")
        self.user = getattr(self.request, "user", None)
        self.change_password_form = None

    def validate(self, attrs):
        attrs = super().validate(attrs)

        self.change_password_form = self.change_password_form_class(
            user=self.user, data=attrs
        )

        if not self.change_password_form.is_valid():
            raise serializers.ValidationError(self.change_password_form.errors)

        return attrs

    def save(self):
        self.change_password_form.save()

        from django.contrib.auth import update_session_auth_hash

        update_session_auth_hash(self.request, self.user)


class ResetPasswordSerializerV1(serializers.Serializer):
    """
    Reset a user's password.

    Uses django-allauth's ResetPasswordForm in the backend for validation and saving changes.
    """

    email = serializers.EmailField()

    reset_password_form_class = ResetUserPasswordForm

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.request = self.context.get("request")
        self.reset_password_form = None

    def validate(self, attrs):
        attrs = super().validate(attrs)

        self.reset_password_form = self.reset_password_form_class(
            data=attrs
        )

        if not self.reset_password_form.is_valid():
            raise serializers.ValidationError(self.reset_password_form.errors)

        return attrs

    def save(self):
        return self.reset_password_form.save(self.request)


class ResetPasswordFromKeySerializerV1(serializers.Serializer):
    """
    Reset a user's password using the provided key.

    Uses django-allauth's UserTokenForm in the backend for processing the key.
    """

    key = serializers.CharField(max_length=128)
    uidb36 = serializers.CharField(max_length=128)

    password1 = serializers.CharField(max_length=128)
    password2 = serializers.CharField(max_length=128)

    reset_password_key_form_class = ResetPasswordKeyForm  # Used to set the password
    user_token_form_class = UserTokenForm  # Used to retrieve the user from a key

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.request = self.context.get("request")
        self.reset_user = None
        self.reset_password_key_form = None

    def _get_user_from_key(self, attrs):
        self.user_token_form = self.user_token_form_class(
            data={
                "key": attrs.get("key", None),
                "uidb36": attrs.get("uidb36", None),
            }
        )

        if not self.user_token_form.is_valid():
            raise serializers.ValidationError(self.user_token_form.errors)

        return self.user_token_form.reset_user

    def validate(self, attrs):
        attrs = super().validate(attrs)

        self.reset_user = self._get_user_from_key(attrs)

        self.reset_password_key_form = self.reset_password_key_form_class(
            user=self.reset_user,
            data={
                "password1": attrs["password1"],
                "password2": attrs["password2"]
            }
        )

        if not self.reset_password_key_form.is_valid():
            raise serializers.ValidationError(self.reset_password_key_form.errors)

        return attrs

    def save(self):
        self.reset_password_key_form.save()
        if self.reset_user.force_password_reset is True:

            self.reset_user.force_password_reset = False
            self.reset_user.save()

        signals.password_reset.send(sender=self.reset_user.__class__,
                                    request=self.request,
                                    user=self.reset_user)


class TokenSerializerV1(serializers.ModelSerializer):
    """
    Serializer for Token model - adds additional status information on whether the user account is active and
    whether a password reset has been requested.
    """

    class Meta:
        model = Token
        fields = ("key",)

    def to_representation(self, instance):
        ret = super().to_representation(instance)

        ret["is_active"] = instance.user.is_active
        ret["force_password_reset"] = instance.user.force_password_reset

        return ret
