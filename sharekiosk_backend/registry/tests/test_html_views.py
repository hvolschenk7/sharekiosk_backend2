from sharekiosk_backend.clients.tests.factories import IndividualClientFactory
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
        assert str(account.account_id) in fragment
        assert test_view.message == "Retrieved 1 record(s)."

    def test_get_html_fragment_uuid_filter(self, rf):
        client = IndividualClientFactory.create()
        account = AccountFactory.create(account_id=client.account_id)
        filtered_holdings = AccountFactory.create()

        test_view = AccountHTMLTableView()
        request = rf.get(f"/?client_uuid={client.uuid}")
        test_view.request = request
        fragment = test_view._get_html_fragment(request)

        assert test_view.success is True
        assert test_view.message == "Retrieved 1 record(s)."
        assert str(account.account_id) in fragment
        assert str(filtered_holdings.account_id) not in fragment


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

    def test_get_html_fragment_uuid_filter(self, rf):
        client = IndividualClientFactory.create()
        position = PositionFactory.create(account_id=client.account_id)
        filtered_positions = PositionFactory.create()

        test_view = PositionHTMLTableView()
        request = rf.get(f"/?client_uuid={client.uuid}")
        test_view.request = request
        fragment = test_view._get_html_fragment(request)

        assert test_view.success is True
        assert test_view.message == "Retrieved 1 record(s)."
        assert str(position.account_id) in fragment
        assert str(filtered_positions.account_id) not in fragment
