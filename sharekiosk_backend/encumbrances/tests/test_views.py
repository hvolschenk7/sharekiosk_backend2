import pytest

from django.core.exceptions import PermissionDenied

from ..views import EncumbranceListView


class TestEncumbranceListView:
    def test_get_context_data(self, rf):
        test_view = EncumbranceListView()
        test_view.object_list = []
        request = rf.get("/encumbrances/")
        test_view.request = request

        assert "view" in test_view.get_context_data().keys()

    def test_get_unauthorized(self, rf, logged_in_user):
        with pytest.raises(PermissionDenied):
            request = rf.get("/encumbrances/")
            request.user = logged_in_user
            EncumbranceListView.as_view()(
                request
            )

    @pytest.mark.webtest
    def test_ui_view(self, live_server, admin_browser):
        admin_browser.get(f"{live_server.url}/encumbrances/")

        # Test presence of search-box
        admin_browser.find_element_by_id("search-box")
