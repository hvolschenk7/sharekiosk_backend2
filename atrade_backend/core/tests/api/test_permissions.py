from django.contrib.auth.models import AnonymousUser

from ...api.permissions import IsAuthenticatedSuperUser


class TestIsAuthenticatedSuperUser:
    def test_has_permission(self, rf, admin_user):
        request = rf.get("/")
        request.user = admin_user
        assert IsAuthenticatedSuperUser().has_permission(request, None) is True

    def test_has_permission_none(self, rf):
        request = rf.get("/")
        request.user = None
        assert IsAuthenticatedSuperUser().has_permission(request, None) is False

    def test_has_permission_not_active(self, rf, logged_in_user):
        request = rf.get("/")
        logged_in_user.is_active = False
        logged_in_user.is_superuser = True
        request.user = logged_in_user
        assert IsAuthenticatedSuperUser().has_permission(request, None) is False

    def test_has_permission_not_superuser(self, rf, logged_in_user):
        request = rf.get("/")
        logged_in_user.is_active = True
        logged_in_user.is_superuser = False
        request.user = logged_in_user
        assert IsAuthenticatedSuperUser().has_permission(request, None) is False

    def test_has_permission_not_authenticated(self, rf):
        request = rf.get("/")
        user = AnonymousUser()
        user.is_active = True
        user.is_superuser = True

        request.user = user
        assert IsAuthenticatedSuperUser().has_permission(request, None) is False
