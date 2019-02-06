from unittest import mock

import pytest
from allauth.account.forms import default_token_generator
from allauth.account.models import EmailAddress
from allauth.account.utils import user_pk_to_url_str
from django.contrib.auth import authenticate
from rest_framework.exceptions import ValidationError

from atrade_backend.users.tests.factories import (
    TokenFactory,
    UserFactory,
    get_test_password,
)
from ....users.api.serializers import (
    TokenSerializerV1,
    LoginSerializerV1,
    ChangePasswordSerializerV1,
    ResetPasswordSerializerV1,
    ResetPasswordFromKeySerializerV1,
)


class TestLoginSerializerV1:
    def test_validate(self, api_user):
        serializer = LoginSerializerV1()
        attrs = serializer.validate(
            {"username": api_user.username, "password": get_test_password()}
        )

        assert attrs["user"] == api_user

    def test_validate_no_username(self):
        with pytest.raises(ValidationError) as exinfo:
            serializer = LoginSerializerV1()
            serializer.validate({"password": "test_123"})

        assert exinfo.value.detail[0].code == "username_required"

    def test_validate_no_password(self):
        with pytest.raises(ValidationError) as exinfo:
            serializer = LoginSerializerV1()
            serializer.validate({"username": "test_username"})

        assert exinfo.value.detail[0].code == "password_required"

    def test_validate_user_inactive(self, api_user):
        with pytest.raises(ValidationError) as exinfo:
            api_user.set_password("test_123")
            api_user.is_active = False
            api_user.save()

            serializer = LoginSerializerV1()
            serializer.validate({"username": api_user.username, "password": "test_123"})

        assert exinfo.value.detail[0].code == "inactive_account"

    def test_validate_invalid_username(self):
        with pytest.raises(ValidationError) as exinfo:
            serializer = LoginSerializerV1()
            serializer.validate({"username": "test_username", "password": "test_123"})

        assert exinfo.value.detail[0].code == "invalid_username"

    def test_validate_invalid_password(self, api_user):
        with pytest.raises(ValidationError) as exinfo:
            api_user.set_password("test_123")
            api_user.save()

            serializer = LoginSerializerV1()
            serializer.validate(
                {"username": api_user.username, "password": "wrong_password"}
            )

        assert exinfo.value.detail[0].code == "invalid_password"

    def test_validate_no_registered_email(self):
        with pytest.raises(ValidationError) as exinfo:
            user = UserFactory.build()
            user.set_password("test_123")
            user.save()

            EmailAddress.objects.get_primary(
                user
            ).delete()  # Delete address that was created on user save.

            serializer = LoginSerializerV1()
            serializer.validate({"username": user.username, "password": "test_123"})

        assert exinfo.value.detail[0].code == "no_registered_email"

    def test_validate_email_not_verified(self, api_user):
        with pytest.raises(ValidationError) as exinfo:
            api_user.set_password("test_123")
            api_user.save()

            email = EmailAddress.objects.get_primary(api_user)
            email.verified = False
            email.save()

            serializer = LoginSerializerV1()
            serializer.validate({"username": api_user.username, "password": "test_123"})

        assert exinfo.value.detail[0].code == "email_not_verified"


class TestChangePasswordSerializerV1:
    def test_validate(self, api_user):

        serializer = ChangePasswordSerializerV1()
        api_user.set_password("!OldPWD123")
        api_user.save()

        serializer.user = api_user
        attrs = serializer.validate(
            {
                "oldpassword": "!OldPWD123",
                "password1": "!TestPWD123",
                "password2": "!TestPWD123",
            }
        )

        assert attrs["oldpassword"] == "!OldPWD123"
        assert attrs["password1"] == "!TestPWD123"
        assert attrs["password2"] == "!TestPWD123"

    def test_validate_missing_fields_raises_exception(self):

        with pytest.raises(ValidationError) as exinfo:
            serializer = ChangePasswordSerializerV1()
            serializer.validate({"password2": "!TestPWD123"})

        assert exinfo.value.detail["oldpassword"][0].code == "invalid"
        assert exinfo.value.detail["password1"][0].code == "invalid"

        with pytest.raises(ValidationError) as exinfo:
            serializer = ChangePasswordSerializerV1()
            serializer.validate({"password1": "!TestPWD123"})

        assert exinfo.value.detail["oldpassword"][0].code == "invalid"
        assert exinfo.value.detail["password2"][0].code == "invalid"

    def test_validate_no_match_raises_exception(self, api_user):
        api_user.set_password("!OldPWD123")
        api_user.save()

        with pytest.raises(ValidationError) as exinfo:
            serializer = ChangePasswordSerializerV1()
            serializer.user = api_user
            serializer.validate(
                {
                    "oldpassword": "!OldPWD123",
                    "password1": "!TestPWD123",
                    "password2": "!123TestPWD",
                }
            )

        assert exinfo.value.detail["password2"][0].code == "invalid"

    def test_validate_rule_violations_raises_exception(self, api_user):
        api_user.set_password("!OldPWD123")
        api_user.save()

        with pytest.raises(ValidationError) as exinfo:
            serializer = ChangePasswordSerializerV1()
            serializer.user = api_user
            serializer.validate(
                {"oldpassword": "!OldPWD123", "password1": "123", "password2": "123"}
            )

        assert (
            len(exinfo.value.detail["password1"]) == 3
        )  # Too short, too common, contains only digits

    def test_save_changes_password(self, api_user):
        with mock.patch("django.contrib.auth.update_session_auth_hash", autospec=True):
            api_user.set_password("!Original123")
            api_user.save()

            assert (
                authenticate(username=api_user.username, password="!Original123")
                is not None
            )

            serializer = ChangePasswordSerializerV1()
            serializer.user = api_user
            serializer.validate(
                {
                    "oldpassword": "!Original123",
                    "password1": "!Changed123",
                    "password2": "!Changed123",
                }
            )
            serializer.save()

            assert (
                authenticate(username=api_user.username, password="!Changed123")
                is not None
            )


class TestResetPasswordSerializerV1:
    def test_validate(self, api_user):

        serializer = ResetPasswordSerializerV1()
        attrs = serializer.validate({"email": api_user.email})

        assert attrs["email"] == api_user.email

    def test_validate_missing_fields_raises_exception(self):
        with pytest.raises(ValidationError) as exinfo:
            serializer = ResetPasswordSerializerV1()
            serializer.validate({})

        assert exinfo.value.detail["email"][0].code == "invalid"


class TestResetPasswordFromKeySerializerV1:
    def test_validate(self, api_user):
        uidb36 = user_pk_to_url_str(api_user)
        key = default_token_generator.make_token(api_user)

        serializer = ResetPasswordFromKeySerializerV1()
        serializer.validate(
            {
                "uidb36": uidb36,
                "key": key,
                "password1": "!NewPassword123",
                "password2": "!NewPassword123",
            }
        )

        assert serializer.reset_user == api_user

    def test_validate_missing_fields_raises_exception(self):
        with pytest.raises(ValidationError) as exinfo:
            serializer = ResetPasswordFromKeySerializerV1()
            serializer.validate(
                {"password1": "!NewPassword123", "password2": "!NewPassword123"}
            )

        assert exinfo.value.detail["uidb36"][0].code == "invalid"
        assert exinfo.value.detail["key"][0].code == "invalid"


class TestTokenSerializerV1:
    def test_to_representation(self):

        token = TokenFactory.build()
        serializer = TokenSerializerV1()
        ret = serializer.to_representation(token)

        assert ret["key"] == token.key
        assert ret["is_active"] == token.user.is_active
        assert ret["force_password_reset"] == token.user.force_password_reset
