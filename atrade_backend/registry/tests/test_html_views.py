import pytest
from django.http import Http404

from atrade_backend.clients.tests.factories import IndividualClientFactory
from ..models import Holdings
from ..html_views import HoldingsHTMLTableView
from .factories import HoldingsFactory


class TestHoldingsHTMLTableView:
    def test_sort_table_data_sorts_and_moves_cash_to_bottom(self):
        symbol_a = {"symbol": "AAA"}
        symbol_b = {"symbol": "AAA"}
        symbol_c = {"symbol": "AAA"}
        symbol_cash = {"symbol": Holdings.CASH_SYMBOL}

        assert HoldingsHTMLTableView._sort_table_data(
            [symbol_b, symbol_a, symbol_cash, symbol_c]
        ) == [symbol_a, symbol_b, symbol_c, symbol_cash]

    def test_sort_table_data_none(self):
        assert HoldingsHTMLTableView._sort_table_data([]) == []

    def test_get_table_data_single_account_also_sorts_table(self):
        holdings_a = HoldingsFactory.build(account_id="12345", symbol="AAA")
        holdings_b = HoldingsFactory.build(account_id="12345", symbol="BBB")
        holdings_c = HoldingsFactory.build(account_id="12345", symbol="CCC")
        holdings_cash = HoldingsFactory(account_id="12345", symbol=Holdings.CASH_SYMBOL)

        test_view = HoldingsHTMLTableView()
        test_view.object_list = [holdings_b, holdings_a, holdings_cash, holdings_c]
        data = test_view.get_table_data()

        assert len(data) == 4
        assert data[0]["symbol"] == holdings_a.symbol
        assert data[1]["symbol"] == holdings_b.symbol
        assert data[2]["symbol"] == holdings_c.symbol
        assert data[3]["symbol"] == holdings_cash.symbol

    def test_get_html_fragment_404_reports_zero_record_count(self, rf):
        test_view = HoldingsHTMLTableView()
        request = rf.get("/")
        test_view.request = request
        test_view._get_html_fragment(rf.get("/"))

        assert test_view.success is True
        assert test_view.message == "Retrieved 0 record(s)."

    def test_get_html_fragment_no_filter(self, rf):
        holdings = HoldingsFactory.create()

        test_view = HoldingsHTMLTableView()
        request = rf.get("/")
        test_view.request = request
        fragment = test_view._get_html_fragment(request)

        assert test_view.success is True
        assert str(holdings.account_id) in fragment
        assert test_view.message == "Retrieved 1 record(s)."

    def test_get_html_fragment_uuid_filter(self, rf):
        client = IndividualClientFactory.create(account_id="12345")
        holdings = HoldingsFactory.create(account_id=client.account_id)
        filtered_holdings = HoldingsFactory.create()

        test_view = HoldingsHTMLTableView()
        request = rf.get(f"/?client_uuid={client.uuid}")
        test_view.request = request
        fragment = test_view._get_html_fragment(request)

        assert test_view.success is True
        assert test_view.message == "Retrieved 1 record(s)."
        assert str(holdings.account_id) in fragment
        assert str(filtered_holdings.account_id) not in fragment
