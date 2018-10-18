from django.contrib.auth.models import AnonymousUser, Permission
from django.contrib.contenttypes.models import ContentType

from ...models import Client
from ...api.permissions import ClientViewPermission


class TestClientViewPermission:
    def test_has_permission(self, rf, logged_in_user):
        content_type = ContentType.objects.get_for_model(Client)

        logged_in_user.user_permissions.add(
            Permission.objects.get(codename="view_client", content_type=content_type)
        )
        request = rf.get("/")
        request.user = logged_in_user
        assert ClientViewPermission().has_permission(request, None) is True

    def test_has_permission_unauthorized(self, rf, logged_in_user):
        request = rf.get("/")
        request.user = logged_in_user
        assert ClientViewPermission().has_permission(request, None) is False

    def test_has_permission_none(self, rf):
        request = rf.get("/")
        request.user = None
        assert ClientViewPermission().has_permission(request, None) is False

    def test_has_permission_not_authenticated(self, rf):
        request = rf.get("/")
        user = AnonymousUser()

        request.user = user
        assert ClientViewPermission().has_permission(request, None) is False
