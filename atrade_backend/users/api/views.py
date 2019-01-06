from rest_framework.authentication import TokenAuthentication
from rest_framework.permissions import IsAuthenticatedOrReadOnly
from rest_framework.views import APIView
from django.utils.translation import ugettext_lazy as _

from atrade_backend.core.views import JsonResponseResultMixin
from atrade_backend.users.models import User


class UserExistsAPIViewV1(JsonResponseResultMixin, APIView):
    authentication_classes = (TokenAuthentication,)

    permission_classes = (IsAuthenticatedOrReadOnly,)

    def get(self, request, username, **kwargs):
        if User.objects.filter(username=username).exists():
            return self.get_result(True, _(f"User '{username}' exists."), None)
        else:
            return self.get_result(False, _(f"User '{username}' does not exist"), None)


user_exists_view_v1 = UserExistsAPIViewV1.as_view()
