import pytest

from ..html_views import AccountHTMLTableView, PositionHTMLTableView
from .factories import AccountFactory, PositionFactory


class TestAccountHTMLTableView:
    def test_get_html_fragment_404_reports_zero_record_count(self, rf):
        test_view = AccountHTMLTableView()
        request = rf.get("/")
        test_view.request = request
        test_view._get_html_fragment(rf.get("/"))

        assert test_view.success is True
        assert test_view.message == "Retrieved 0 record(s)."

    def test_get_html_fragment_no_filter(self, rf):
        account = AccountFactory.create()

        test_view = AccountHTMLTableView()
        request = rf.get("/")
        test_view.request = request
        fragment = test_view._get_html_fragment(request)

        assert test_view.success is True
        assert str(account.id) in fragment
        assert test_view.message == "Retrieved 1 record(s)."

    @pytest.mark.django_db
    def test_get_html_fragment_uuid_filter(self, rf, request):
        account = AccountFactory.create()
        filtered_holdings = AccountFactory.create()

        request.addfinalizer(account.client.delete)
        request.addfinalizer(account.delete)
        request.addfinalizer(filtered_holdings.client.delete)
        request.addfinalizer(filtered_holdings.delete)

        test_view = AccountHTMLTableView()
        request = rf.get(f"/?client_uuid={account.client.uuid}")
        test_view.request = request
        fragment = test_view._get_html_fragment(request)

        assert test_view.success is True
        assert test_view.message == "Retrieved 1 record(s)."
        assert str(account.id) in fragment
        assert str(filtered_holdings.id) not in fragment


class TestPositionHTMLTableView:
    def test_get_html_fragment_404_reports_zero_record_count(self, rf):
        test_view = PositionHTMLTableView()
        request = rf.get("/")
        test_view.request = request
        test_view._get_html_fragment(rf.get("/"))

        assert test_view.success is True
        assert test_view.message == "Retrieved 0 record(s)."

    def test_get_html_fragment_no_filter(self, rf):
        position = PositionFactory.create()

        test_view = PositionHTMLTableView()
        request = rf.get("/")
        test_view.request = request
        fragment = test_view._get_html_fragment(request)

        assert test_view.success is True
        assert str(position.account_id) in fragment
        assert test_view.message == "Retrieved 1 record(s)."

    def test_get_html_fragment_uuid_filter(self, rf, request):
        account = AccountFactory.create()
        position = PositionFactory.create(account_id=account.id)
        filtered_positions = PositionFactory.create()

        request.addfinalizer(account.client.delete)
        request.addfinalizer(account.delete)
        request.addfinalizer(position.delete)
        request.addfinalizer(filtered_positions.delete)

        test_view = PositionHTMLTableView()
        request = rf.get(f"/?client_uuid={account.client.uuid}")
        test_view.request = request
        fragment = test_view._get_html_fragment(request)

        assert test_view.success is True
        assert test_view.message == "Retrieved 1 record(s)."
        assert str(position.account_id) in fragment
        assert str(filtered_positions.account_id) not in fragment
