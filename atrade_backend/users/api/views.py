from rest_auth.views import LoginView, PasswordChangeView
from rest_framework.authentication import TokenAuthentication

from django.utils.translation import ugettext_lazy as _

from atrade_backend.core.api import serializers
from atrade_backend.core.views import JsonResponseResultMixin


class LoginAPIViewV1(JsonResponseResultMixin, LoginView):
    def get_response(self):
        serializer_class = self.get_response_serializer()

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


class ChangePasswordAPIViewV1(JsonResponseResultMixin, PasswordChangeView):
    authentication_classes = (TokenAuthentication,)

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
