
from django.contrib.auth.models import AnonymousUser, Permission
from django.contrib.contenttypes.models import ContentType

from ...models import Encumbrance
from ...api.permissions import EncumbranceViewPermission


class TestEncumbranceViewPermission:
    def test_has_permission(self, rf, logged_in_user):
        content_type = ContentType.objects.get_for_model(Encumbrance)

        logged_in_user.user_permissions.add(
            Permission.objects.get(codename="view_encumbrance", content_type=content_type)
        )
        request = rf.get("/")
        request.user = logged_in_user
        assert EncumbranceViewPermission().has_permission(request, None) is True

    def test_has_permission_unauthorized(self, rf, logged_in_user):
        request = rf.get("/")
        request.user = logged_in_user
        assert EncumbranceViewPermission().has_permission(request, None) is False

    def test_has_permission_none(self, rf):
        request = rf.get("/")
        request.user = None
        assert EncumbranceViewPermission().has_permission(request, None) is False

    def test_has_permission_not_authenticated(self, rf):
        request = rf.get("/")
        user = AnonymousUser()

        request.user = user
        assert EncumbranceViewPermission().has_permission(request, None) is False
