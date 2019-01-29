from django.contrib.auth import login as django_login, logout as django_logout
from django.conf import settings

from allauth.account.views import sensitive_post_parameters_m
from django.core.exceptions import ObjectDoesNotExist
from rest_framework.authentication import TokenAuthentication

from django.utils.translation import ugettext_lazy as _
from rest_framework.authtoken.models import Token
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.views import APIView

from atrade_backend.core.api import serializers
from atrade_backend.core.views import JsonResponseResultMixin
from atrade_backend.users.api.serializers import LoginSerializerV1, TokenSerializerV1, ChangePasswordSerializerV1
from atrade_backend.users.utils import create_token


class LoginAPIViewV1(JsonResponseResultMixin, GenericAPIView):
    """
    Check the credentials and return the REST Token if the credentials are valid and authenticated. Loosely based
    on django-rest-auth's 'LoginView'.

    Calls Django Auth login method to register User ID in Django session framework

    Accept the following POST parameters: username, password. Return the REST Framework Token Object's key.
    """

    permission_classes = (AllowAny,)
    serializer_class = LoginSerializerV1
    token_model = Token

    @sensitive_post_parameters_m
    def dispatch(self, *args, **kwargs):
        return super().dispatch(*args, **kwargs)

    def login(self):
        self.user = self.serializer.validated_data["user"]

        self.token = create_token(self.token_model, self.user, self.serializer)

        django_login(self.request, self.user)

    def get_response(self):
        serializer_class = TokenSerializerV1

        serializer = serializer_class(
            instance=self.token, context={"request": self.request}
        )

        return self.build_response(True, _("Login succeeded!"), serializer.data)

    def post(self, request, *args, **kwargs):
        self.request = request
        self.serializer = self.get_serializer(
            data=self.request.data, context={"request": request}
        )

        if self.serializer.is_valid():
            self.login()

            return self.get_response()

        return self.build_response(
            False,
            _("Login failed!"),
            serializers.get_error_details(self.serializer.errors),
        )


login_view_v1 = LoginAPIViewV1.as_view()


class LogoutView(JsonResponseResultMixin, APIView):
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
            return self.build_response(
                False,
                _("ACCOUNT_LOGOUT_ON_GET has been disabled. Please logout using POST instead."),
                [],
            )

    def post(self, request, *args, **kwargs):
        return self.logout(request)

    def logout(self, request):
        try:
            request.user.auth_token.delete()
        except (AttributeError, ObjectDoesNotExist):
            pass

        django_logout(request)

        return self.build_response(
            True,
            _("Successfully logged out."),
            [],
        )


logout_view_v1 = LogoutView.as_view()


class ChangePasswordAPIViewV1(JsonResponseResultMixin, GenericAPIView):
    """
    API vor changing a user's password. Loosely based on django-rest-auth's 'PasswordChange' view.

    Accepts the following POST parameters: new_password1, new_password2

    Returns the success/fail message.
    """
    authentication_classes = (TokenAuthentication,)
    serializer_class = ChangePasswordSerializerV1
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

            return self.build_response(True, _("New password has been saved."), None)

        else:
            return self.build_response(
                False,
                _("Password change failed!"),
                serializers.get_error_details(serializer.errors),
            )


change_password_view_v1 = ChangePasswordAPIViewV1.as_view()
