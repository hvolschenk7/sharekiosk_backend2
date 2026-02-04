from allauth.account import app_settings
from allauth.account.models import EmailConfirmationHMAC, EmailConfirmation
from django.contrib.auth import logout as django_logout, get_user_model
from django.contrib.auth.models import update_last_login
from django.conf import settings
from django.contrib.auth import login as django_login

from allauth.account.views import sensitive_post_parameters_m
from django.http import Http404
from rest_framework.authentication import TokenAuthentication

from django.utils.translation import gettext_lazy as _
from rest_framework.authtoken.models import Token
from rest_framework.exceptions import ValidationError
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView

from sharekiosk_backend.core.api import serializers
from sharekiosk_backend.core.views import JsonResultResponse
from sharekiosk_backend.users import utils
from sharekiosk_backend.users.api.serializers import (
    LoginSerializerV2,
    TokenSerializerV2,
    ChangePasswordSerializerV2,
    ResetPasswordSerializerV2,
    ResetPasswordFromKeySerializerV2,
)


class LoginAPIViewV2(GenericAPIView):
    """
    Check the credentials and return the REST Token if the credentials are valid and authenticated. Loosely based
    on django-rest-auth's 'LoginView'.

    Calls Django Auth login method to register User ID in Django session framework

    Accept the following POST parameters: username, password. Return the REST Framework Token Object's key.
    """

    permission_classes = (AllowAny,)
    serializer_class = LoginSerializerV2
    token_model = Token

    @sensitive_post_parameters_m
    def dispatch(self, *args, **kwargs):
        return super().dispatch(*args, **kwargs)

    def login(self):
        self.user = self.serializer.validated_data["user"]
        django_login(
            self.request,
            self.user,
            backend="allauth.account.auth_backends.AuthenticationBackend",
        )
        self.token = self.user.auth_token
        update_last_login(None, self.user)

    def get_response(self):
        serializer_class = TokenSerializerV2

        serializer = serializer_class(
            instance=self.token, context={"request": self.request}
        )

        return JsonResultResponse(True, _("Login succeeded!"), serializer.data)

    def post(self, request, *args, **kwargs):
        self.request = request
        self.serializer = self.get_serializer(
            data=self.request.data, context={"request": request}
        )

        if self.serializer.is_valid():
            self.login()

            return self.get_response()

        return JsonResultResponse(
            False,
            _("Login failed!"),
            serializers.get_error_details(self.serializer.errors),
        )


login_view_v2 = LoginAPIViewV2.as_view()


class LogoutAPIViewV2(APIView):
    """
    Calls Django logout method and deletes the Token object assigned to the current User object. Loosely based
    on django-rest-auth's 'Logout' view.

    Accepts/Returns nothing.
    """

    authentication_classes = (TokenAuthentication,)
    permission_classes = (AllowAny,)

    def get(self, request, *args, **kwargs):
        if getattr(settings, "ACCOUNT_LOGOUT_ON_GET", False):
            return self.logout(request)
        else:
            return JsonResultResponse(
                False,
                _(
                    "ACCOUNT_LOGOUT_ON_GET has been disabled. Please logout using POST instead."
                ),
                [],
            )

    def post(self, request, *args, **kwargs):
        return self.logout(request)

    def logout(self, request):
        django_logout(request)

        return JsonResultResponse(True, _("Successfully logged out."), [])


logout_view_v2 = LogoutAPIViewV2.as_view()


class ChangePasswordAPIViewV2(GenericAPIView):
    """
    API for changing a user's password. Loosely based on django-rest-auth's 'PasswordChange' view.

    Accepts the following POST parameters: new_password1, new_password2

    Returns the success/fail message.
    """

    authentication_classes = (TokenAuthentication,)
    serializer_class = ChangePasswordSerializerV2
    permission_classes = (IsAuthenticated,)

    @sensitive_post_parameters_m
    def dispatch(self, *args, **kwargs):
        return super().dispatch(*args, **kwargs)

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)

        if serializer.is_valid():
            serializer.save()

            # Also reset force password reset flag
            user = request.auth.user
            user.force_password_reset = False
            user.save()

            return JsonResultResponse(True, _("New password has been saved."), None)

        else:
            return JsonResultResponse(
                False,
                _("Password change failed!"),
                serializers.get_error_details(serializer.errors),
            )


change_password_view_v2 = ChangePasswordAPIViewV2.as_view()


class ResetPasswordAPIViewV2(GenericAPIView):
    """
    API for initiating resetting a user's password.
    """

    serializer_class = ResetPasswordSerializerV2
    permission_classes = (AllowAny,)

    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)

        if serializer.is_valid():
            email = serializer.save()

            return JsonResultResponse(
                True, _("Password reset email has been sent!"), [{"email": email}]
            )

        else:
            return JsonResultResponse(
                False,
                _("Failed to send password reset email!"),
                serializers.get_error_details(serializer.errors),
            )


reset_password_view_v2 = ResetPasswordAPIViewV2.as_view()


class ResetPasswordFromKeyAPIViewV2(GenericAPIView):
    """
    API for resetting a user's password using the key that was emailed to them.
    """

    serializer_class = ResetPasswordFromKeySerializerV2
    permission_classes = (AllowAny,)

    token_model = Token

    def __init__(self, **kwargs):
        super().__init__(**kwargs)

        self.request = None
        self.serializer = None
        self.token = None

    @sensitive_post_parameters_m
    def dispatch(self, *args, **kwargs):
        return super().dispatch(*args, **kwargs)

    def login(self, user):
        utils.check_email_verification_status(user)
        django_login(
            self.request,
            user,
            backend="allauth.account.auth_backends.AuthenticationBackend",
        )
        self.token = user.auth_token

    def get_response(self):
        token_data = None

        if self.token is not None:
            serializer_class = TokenSerializerV2
            serializer = serializer_class(
                instance=self.token, context={"request": self.request}
            )

            token_data = serializer.data

        return JsonResultResponse(True, _("Password reset successfully!"), [token_data])

    def post(self, request, **kwargs):
        self.request = request
        self.serializer = self.get_serializer(
            data=self.request.data, context={"request": request}
        )

        if self.serializer.is_valid():
            self.serializer.save()  # Saves the password

            if app_settings.LOGIN_ON_PASSWORD_RESET:
                try:
                    self.login(self.serializer.reset_user)
                except ValidationError as e:
                    return JsonResultResponse(
                        False,
                        _(
                            "Your password was reset, but there appears to be a problem with your account."
                        ),
                        e.get_full_details(),
                    )

            return self.get_response()

        else:
            return JsonResultResponse(
                False,
                _("Failed to reset password."),
                serializers.get_error_details(self.serializer.errors),
            )


reset_password_from_key_view_v2 = ResetPasswordFromKeyAPIViewV2.as_view()


class VerifyEmailFromKeyAPIViewV2(APIView):
    """
    API for verifying a user's email address. Based on django-allauth's 'ConfirmEmailView'.
    """

    permission_classes = (AllowAny,)

    def post(self, request, *args, **kwargs):
        try:
            self.request = request
            self.object = confirmation = self.get_object()

            confirmation.confirm(self.request)

            return JsonResultResponse(
                True,
                _("Email address confirmed!"),
                [{"email": confirmation.email_address.email}],
            )

        except KeyError:
            return JsonResultResponse(
                False,
                _(
                    "Please provide the email confirmation key using the 'key' parameter."
                ),
                [],
            )
        except Http404:
            return JsonResultResponse(
                False,
                _("Could not find email confirmation key - perhaps it has expired?"),
                [],
            )

    def get_object(self, queryset=None):
        key = self.request.data["key"]

        emailconfirmation = EmailConfirmationHMAC.from_key(key)

        if not emailconfirmation:
            if queryset is None:
                queryset = self.get_queryset()
            try:
                emailconfirmation = queryset.get(key=key.lower())
            except EmailConfirmation.DoesNotExist:
                raise Http404()

        return emailconfirmation

    def get_queryset(self):
        qs = EmailConfirmation.objects.all_valid()
        qs = qs.select_related("email_address__user")
        return qs


verify_email_from_key_view_v2 = VerifyEmailFromKeyAPIViewV2.as_view()


class UserExistsAPIViewV2(APIView):
    """
    API for checking if a username already exists.
    """

    permission_classes = (AllowAny,)

    def get_object(self):
        try:
            obj = get_user_model().objects.get(username=self.kwargs["username"].lower())
        except get_user_model().DoesNotExist:
            raise Http404

        # May raise a permission denied
        self.check_object_permissions(self.request, obj)

        return obj

    def post(self, request, *args, **kwargs):
        try:
            self.kwargs["username"] = request.data["username"]
            user = self.get_object()

            return JsonResultResponse(
                True, _("User exists!"), [{"username": user.username}]
            )

        except Http404:
            return JsonResultResponse(False, _("User does not exist."), [])
        except KeyError:
            return JsonResultResponse(
                False,
                _(
                    "Missing username. Please provide a username to look for via the 'username' field."
                ),
                [],
            )


exists_view_v2 = UserExistsAPIViewV2.as_view()
