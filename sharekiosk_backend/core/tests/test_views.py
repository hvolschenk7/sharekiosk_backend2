import pytest
from django.contrib.auth.models import AnonymousUser
from django.core.exceptions import PermissionDenied
from django.core.files.storage import default_storage
from django.db import connection
from django.http import Http404
from django_tenants.utils import get_public_schema_name

from ..views import JsonResultResponse, MediaView


class TestJsonResultResponse:
    def test_get_result(self):
        result = JsonResultResponse(
            True, "test message", {"key_1": "value_1", "key_2": "value_2"}
        )
        assert (
            result.content
            == b'{"success": true, "message": "test message", "data": {"key_1": "value_1", "key_2": "value_2"}}'
        )

    def test_get_result_no_message(self):
        result = JsonResultResponse(False, None, data={"test_key": "test_value"})
        assert (
            result.content
            == b'{"success": false, "message": null, "data": {"test_key": "test_value"}}'
        )

    def test_get_result_no_data(self):
        result = JsonResultResponse(False, "test message")
        assert (
            result.content
            == b'{"success": false, "message": "test message", "data": {}}'
        )


class TestMediaView:
    def test_get_not_authenticated_redirects_to_login_page(self, rf):
        request = rf.get("/media")
        request.user = AnonymousUser()

        response = MediaView.as_view()(request, file_path="/public/dummy.txt")

        assert response.status_code == 302
        assert response.url.startswith("/accounts/login/")

    def test_get_not_staff_member_raises_exception(self, rf, logged_in_user):
        with pytest.raises(PermissionDenied):
            request = rf.get("/media")
            request.user = logged_in_user

            MediaView.as_view()(request, file_path="/public/dummy.txt")

    def test_get_returns_file(self, rf, settings, logged_in_user, media_file):
        settings.SENDFILE_ROOT = default_storage.location

        logged_in_user.is_staff = True
        request = rf.get("/media")
        request.user = logged_in_user

        response = MediaView.as_view()(
            request, file_path=f"/{connection.schema_name}/{media_file}"
        )
        assert response.status_code == 200

    def test_get_wrong_tenant_returns_404(self, rf, logged_in_user, media_file):
        with pytest.raises(Http404):
            logged_in_user.is_staff = True
            request = rf.get("/media")
            request.user = logged_in_user

            MediaView.as_view()(
                request, file_path=f"/{get_public_schema_name()}/{media_file}"
            )
